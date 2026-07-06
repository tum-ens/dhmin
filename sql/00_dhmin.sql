-- DROP TABLE IF EXISTS {output_schema}.{edge_table} CASCADE;
-- DROP TABLE IF EXISTS {output_schema}.{vertex_table} CASCADE;

-- DO $$
-- DECLARE
--     v_changelog_id BIGINT;
-- BEGIN

-- -- create a new changelog id and store it in a variable for later reference in the insert statements
-- SELECT public.fn_begin_changelog('dhmin', 'no comment', session_user::TEXT, '{ags}', 'jajaja') INTO v_changelog_id;

CREATE SCHEMA IF NOT EXISTS {output_schema};

CREATE TABLE IF NOT EXISTS {output_schema}.{edge_table} (
    id BIGINT PRIMARY KEY,
    ags TEXT,
    total_heat_demand NUMERIC,
    peak NUMERIC,
    street_length NUMERIC,
    cnct_quota NUMERIC,
    pipe_exist INTEGER,
    cap_max INTEGER,
    must_build INTEGER,
    geom GEOMETRY,
    source BIGINT,
    target BIGINT
);
CREATE INDEX IF NOT EXISTS {edge_table}_geom_idx ON {output_schema}.{edge_table} USING GIST (geom);

CREATE TABLE IF NOT EXISTS {output_schema}.{vertex_table} (
    id BIGINT PRIMARY KEY,
    ags TEXT,
    init INTEGER,
    capacity INTEGER,
    cost_heat INTEGER,
    geom GEOMETRY,
    in_edges BIGINT[],
    out_edges BIGINT[]
);
CREATE INDEX IF NOT EXISTS {vertex_table}_geom_idx ON {output_schema}.{vertex_table} USING GIST (geom);

CREATE TABLE IF NOT EXISTS {output_schema}.{output_table} (
    pmax DOUBLE PRECISION,
    x DOUBLE PRECISION,
    ags TEXT,
    geom GEOMETRY
);


DELETE FROM {output_schema}.{edge_table} WHERE ags='{ags}';
DELETE FROM {output_schema}.{vertex_table} WHERE ags='{ags}';
DELETE FROM {output_schema}.{output_table} WHERE ags='{ags}';

INSERT INTO {output_schema}.{edge_table}
SELECT
    {id_prefix} + row_number() OVER(),
    -- hashtext(street_id)::bigint,
    -- ('x' || left(md5(street_id), 16))::bit(64)::bigint,
    '{ags}',
    total_heat_demand,
    total_pmax,
    street_length,
    {tech_edge_cnct_quota},
    {tech_edge_pipe_exist},
    {tech_edge_cap_max},
    {tech_edge_must_build},
    geom,
    CAST(NULL as INTEGER),
    CAST(NULL as INTEGER)
FROM {input_schema}.{input_table}
WHERE gemeindeschluessel = '{ags}';

-- CREATE TABLE {output_schema}.{edge_table} AS
-- SELECT
--     row_number() OVER () as id,
--     -- {input_schema}.{input_table}.street_id as id,
--     '{ags}' as ags,
--     total_heat_demand, total_pmax as peak,
--     street_length,
--     {tech_edge_cnct_quota} as cnct_quota,
--     {tech_edge_pipe_exist} as pipe_exist,
--     {tech_edge_cap_max} as cap_max,
--     {tech_edge_must_build} as must_build,
--     geom,
--     CAST(NULL as INTEGER) as source,
--     CAST(NULL as INTEGER) as target,
-- FROM {input_schema}.{input_table};

INSERT INTO {output_schema}.{vertex_table}
SELECT
    {id_prefix} + row_number() OVER(),
    -- hashtext(npj.id)::bigint,
    '{ags}',
    0 as init,
    0 as capacity,
    0 as cost_heat,
    nodes.geom,
    nodes.in_edges, nodes.out_edges
FROM pgr_extractVertices('SELECT id, geom FROM {output_schema}.{edge_table} WHERE ags=''{ags}'' ORDER BY id') as nodes;
-- JOIN basedata.nodes_per_junction npj on
--     nodes.geom = npj.geom;

-- CREATE TABLE {output_schema}.{vertex_table} AS
-- SELECT id, '{ags}' as ags, 0 as init, 0 as capacity,
--     0 as cost_heat,
--     geom, in_edges, out_edges, x, y
-- FROM pgr_extractVertices('SELECT id, geom FROM {output_schema}.{edge_table} ORDER BY id');



WITH
out_going AS (
    SELECT id AS vid, unnest(out_edges) AS eid
    FROM {output_schema}.{vertex_table}
    WHERE ags = '{ags}'
)
UPDATE {output_schema}.{edge_table}
SET source = vid
FROM out_going
WHERE id = eid
    AND ags = '{ags}';


WITH
in_coming AS (
    SELECT id AS vid, unnest(in_edges) AS eid
    FROM {output_schema}.{vertex_table}
    WHERE ags = '{ags}'
)
UPDATE {output_schema}.{edge_table}
SET target = vid
FROM in_coming
WHERE id = eid
    AND ags = '{ags}';


WITH weighted_coords AS (
-- 1. Mathematically calculate the weighted X and Y coordinates
SELECT 
    SUM(ST_X(ST_Centroid(geom)) * total_heat_demand) / NULLIF(SUM(total_heat_demand), 0) AS w_x,
    SUM(ST_Y(ST_Centroid(geom)) * total_heat_demand) / NULLIF(SUM(total_heat_demand), 0) AS w_y,
    MAX(ST_SRID(geom)) AS srid 
FROM linear_heat_density.linear_heat_density
WHERE total_heat_demand > 0 
    AND gemeindeschluessel = '{ags}'
),
weighted_center AS (
-- 2. Reconstruct a single PostGIS point from the weighted coordinates
SELECT 
    ST_SetSRID(ST_MakePoint(w_x, w_y), srid) AS center_point,
    w_x,
    w_y
FROM weighted_coords
WHERE w_x IS NOT NULL 
),
closest_node AS (
-- 3. Use the GiST index (KNN operator <->) to find the closest physical street edge
SELECT 
    s.id AS closest_node_id,
    s.geom AS closest_node_geom,
    ST_Distance(s.geom, c.center_point) AS distance_to_center
FROM dhmin.nodes s
-- WHERE ags = '{ags}'
CROSS JOIN weighted_center c
ORDER BY s.geom <-> c.center_point
LIMIT 1
),
insert_center_node AS (
-- 4. Insert the new node using SELECT to grab variables from the CTEs
-- TODO: Replace these column names with your actual dhmin.nodes schema
INSERT INTO dhmin.nodes (id, ags, init, capacity, cost_heat, geom, in_edges, out_edges)
SELECT 
    {id_prefix},                -- Assuming 0 is the hardcoded ID for your center point
    '{ags}',            -- Your Python variable interpolation
    1,                -- init
    {tech_vertex_cap_source},
    {tech_vertex_cost_heat},
    c.center_point, 
    ARRAY[]::BIGINT[],                     -- Empty array of BIGINTs for in_edges
    ARRAY[{id_prefix}]::BIGINT[]   -- Array containing the nearest node ID
FROM weighted_center c
CROSS JOIN closest_node cn
RETURNING id
),
insert_edge AS (
-- 5. Insert the new edge (wrapped in a CTE so we can chain the UPDATE)
INSERT INTO dhmin.edges (
    id, ags, total_heat_demand, peak, street_length, cnct_quota, pipe_exist, cap_max, must_build, geom, 
    source, target
)
SELECT
    {id_prefix}, 
    '{ags}',
    0,                                                 
    0,                                                 
    cn.distance_to_center,
    0,
    0,
    {tech_vertex_cap_source},
    0,
    ST_MakeLine(c.center_point, cn.closest_node_geom), 
    {id_prefix},                                                 
    cn.closest_node_id                     
FROM weighted_center c
CROSS JOIN closest_node cn
RETURNING ags -- Just returning a dummy value to satisfy the CTE syntax
)
-- 6. Update the closest node to include the new center node (0) in its in_edges array
UPDATE dhmin.nodes n
SET in_edges = array_append(n.in_edges, {id_prefix})
FROM closest_node cn
WHERE n.id = cn.closest_node_id;

CREATE INDEX IF NOT EXISTS {edge_table}_source_idx ON {output_schema}.{edge_table} (source);
CREATE INDEX IF NOT EXISTS {edge_table}_target_idx ON {output_schema}.{edge_table} (target);


DELETE FROM {output_schema}.{edge_table} e1
USING {output_schema}.{edge_table} e2
WHERE
        (
        (e1.source = e2.source 
        AND e1.target = e2.target)
        OR
        (e1.source = e2.target
        AND e1.target = e2.source)
        )
    AND e1.id > e2.id
    AND e1.ags = '{ags}'
    AND e2.ags = '{ags}';

CREATE TEMP VIEW ways_tem_vertices_pgr AS SELECT * FROM {output_schema}.{vertex_table};