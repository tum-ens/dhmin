/*
Purpose:
    Find the street segment that is closest to the heat-demand-weighted spatial center
    of all streets with positive heat demand.

How it works:
    1) Compute weighted average X/Y coordinates from street centroids using `heat_demand`
         as the weight.
    2) Build a PostGIS point (`center_point`) from those weighted coordinates.
    3) Use KNN ordering (`<->`) to return the nearest physical street geometry to that
         weighted center, including its exact distance.

Input table assumptions:
    - `streets(id, heat_demand, geom)`
    - `geom` is in a valid SRID (reused dynamically).

Output:
    Single row: nearest street (`id`, `heat_demand`, `geom`) and
    `distance_to_center`.
*/

WITH weighted_coords AS (
    -- 1. Mathematically calculate the weighted X and Y coordinates
    SELECT 
        SUM(ST_X(ST_Centroid(geom)) * total_heat_demand) / NULLIF(SUM(total_heat_demand), 0) AS w_x,
        SUM(ST_Y(ST_Centroid(geom)) * total_heat_demand) / NULLIF(SUM(total_heat_demand), 0) AS w_y,
        MAX(ST_SRID(geom)) AS srid -- Dynamically grab the coordinate system
    -- TODO: fix whatever this is and use env vars for it = or maybe the format_params from main.py???
    FROM linear_heat_density.linear_heat_density
    WHERE total_heat_demand > 0 -- Optional: Ignore zero-demand streets to speed up aggregation
),
weighted_center AS (
    -- 2. Reconstruct a single PostGIS point from the weighted coordinates
    SELECT ST_SetSRID(ST_MakePoint(w_x, w_y), srid) AS center_point
    FROM weighted_coords
    WHERE w_x IS NOT NULL -- Ensures we don't fail if total heat_demand was 0
)
-- 3. Use the GiST index (KNN operator <->) to find the closest physical street edge
SELECT 
    s.street_id,
    s.total_heat_demand,
    s.geom,
    ST_Distance(s.geom, c.center_point) AS distance_to_center
FROM linear_heat_density.linear_heat_density s
CROSS JOIN weighted_center c
ORDER BY s.geom <-> c.center_point
LIMIT 1;