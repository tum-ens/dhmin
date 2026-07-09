
-- DO $$
-- DECLARE
--     v_changelog_id BIGINT;
-- BEGIN
-- -- create a new changelog id and store it in a variable for later reference in the insert statements
-- SELECT public.fn_begin_changelog('dhmin', 'no comment', session_user::TEXT, '{ags}', 'jajaja') INTO v_changelog_id;

WITH weighted_coords AS (
    -- 1. Mathematically calculate the weighted X and Y coordinates
    SELECT SUM(ST_X(ST_Centroid(geom)) * total_heat_demand) / NULLIF(SUM(total_heat_demand), 0) AS w_x,
        SUM(ST_Y(ST_Centroid(geom)) * total_heat_demand) / NULLIF(SUM(total_heat_demand), 0) AS w_y,
        MAX(ST_SRID(geom)) AS srid
    FROM linear_heat_density.linear_heat_density
    WHERE total_heat_demand > 0
        AND gemeindeschluessel = '{ags}'
),
weighted_center AS (
    -- 2. Reconstruct a single PostGIS point in the center of the heating demand from the weighted coordinates
    SELECT ST_SetSRID(ST_MakePoint(w_x, w_y), srid) AS center_point,
        w_x,
        w_y
    FROM weighted_coords
    WHERE w_x IS NOT NULL
),

closest_node AS (
    -- 3. Use the GiST index (KNN operator <->) to find the closest physical junction node
    --    The artificial powerplant will be linked here
    SELECT s.id AS closest_node_id,
        s.geom AS closest_node_geom,
        ST_Distance(s.geom, c.center_point) AS distance_to_center
    FROM dhmin.nodes s
        CROSS JOIN weighted_center c
    WHERE ags = '{ags}'
    ORDER BY s.geom <->c.center_point
    LIMIT 1
),

insert_center_node AS (
    -- 4. Insert the new node using SELECT to grab variables from the CTEs
    INSERT INTO dhmin.nodes
    SELECT 
        {id_prefix},                      -- Assuming 0 is the hardcoded ID for your center point
        '{ags}',
        1 as init,
        {tech_vertex_cap_source},
        {tech_vertex_cost_heat},
        c.center_point as geom,
        ARRAY []::BIGINT [] as in_edges,
        ARRAY [{id_prefix}]::BIGINT [] as out_edges -- Array containing the artificial edge
    FROM weighted_center c
        CROSS JOIN closest_node cn
    RETURNING id -- Just returning a dummy value to satisfy the CTE syntax
),
insert_edge AS (
    -- 5. Insert the artificial edge (wrapped in a CTE so we can chain the UPDATE)
    INSERT INTO dhmin.edges
    SELECT 
        {id_prefix} as id,
        '{ags}',
        0 as total_heat_demand,
        0 as peak,
        cn.distance_to_center as street_length,
        0 as cnct_quota,
        0 as pipe_exist,
        {tech_vertex_cap_source},
        0 as must_build,
        ST_MakeLine(c.center_point, cn.closest_node_geom) as geom,
        {id_prefix} as source,
        cn.closest_node_id as target
    FROM weighted_center c
        CROSS JOIN closest_node cn
    RETURNING ags -- Just returning a dummy value to satisfy the CTE syntax
)

-- 6. Update the closest node to include the new center node (0) in its in_edges array
UPDATE dhmin.nodes n
SET in_edges = array_append(n.in_edges, {id_prefix})
FROM closest_node cn
WHERE n.id = cn.closest_node_id;

-- 7. Create Indexes for performant retrieval
CREATE INDEX IF NOT EXISTS {edge_table}_source_idx ON {output_schema}.{edge_table} (source);
CREATE INDEX IF NOT EXISTS {edge_table}_target_idx ON {output_schema}.{edge_table} (target);