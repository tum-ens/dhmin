-- 1. import edges from Linear Heat Density
INSERT INTO {output_schema}.{edge_table}
SELECT
    -- Deterministic id assignment: row_number() without ORDER BY follows the arbitrary
    -- scan order and changes between runs, which made the downstream parallel-edge
    -- deduplication (04_dhmin_fix.sql) keep a different edge each run and thus produced
    -- non-reproducible optimization results.
    {id_prefix} + row_number() OVER(ORDER BY ST_AsBinary(geom), total_heat_demand, street_length) as id,
    '{ags}',
    total_heat_demand,
    total_pmax / 1000,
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

 -- 2. use pdr_extractVerticies to sythesize the nodes
INSERT INTO {output_schema}.{vertex_table}
SELECT
    {id_prefix} + row_number() OVER(ORDER BY ST_AsBinary(nodes.geom)) as id,
    '{ags}',
    0 as init,
    0 as capacity,
    0 as cost_heat,
    nodes.geom,
    nodes.in_edges, nodes.out_edges
FROM pgr_extractVertices('SELECT id, geom FROM {output_schema}.{edge_table} WHERE ags=''{ags}'' ORDER BY id') as nodes;


-- 3. set source and target fields of edges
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