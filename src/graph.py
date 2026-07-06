import os
# NOTE: Intermediate implementation; will be moved to dhmintools.py.

def build_pgr_network_topology(infdb, ags: int) -> None:
    """Builds the pgRouting-compatible network topology from the updated `ways_tem` table.

    Adopted from pylovo:
    https://github.com/tum-ens/pylovo/blob/a052d34a0680cfb8bc89bf0d952af0688cc5d15b/src/pylovo/database/preprocessing_mixin.py#L725

    This method uses the pgRouting 3.8+ workflow:
    1. pgr_extractVertices(): Extracts unique vertices from edge geometries
    2. UPDATE source: Links start points of edges to vertex IDs
    3. UPDATE target: Links end points of edges to vertex IDs

    This replaces the deprecated pgr_createTopology() function.
    """

    ags = infdb.get_env_variable("AGS")
    input_schema = infdb.get_config_value([infdb.get_toolname(), "data", "input_schema"])
    input_table = infdb.get_config_value([infdb.get_toolname(), "data", "input_table"])
    output_schema = infdb.get_config_value([infdb.get_toolname(), "data", "output_schema"])
    output_table = infdb.get_config_value([infdb.get_toolname(), "data", "output_table"])
    edge_table = infdb.get_config_value([infdb.get_toolname(), "data", "edge_table"])
    vertex_table = infdb.get_config_value([infdb.get_toolname(), "data", "vertex_table"])
    id_synthesis_ags_offset = infdb.get_config_value([infdb.get_toolname(), "data", "id_synthesis_ags_offset"])

    # 2. Read all four nested tech_parameters for the edge
    tech_edge_cnct_quota = infdb.get_config_value([infdb.get_toolname(), "tech_parameters", "edge", "cnct_quota"])
    tech_edge_pipe_exist = infdb.get_config_value([infdb.get_toolname(), "tech_parameters", "edge", "pipe_exist"])
    tech_edge_cap_max    = infdb.get_config_value([infdb.get_toolname(), "tech_parameters", "edge", "cap_max"])
    tech_edge_must_build = infdb.get_config_value([infdb.get_toolname(), "tech_parameters", "edge", "must_build"])

    tech_vertex_cost_heat = infdb.get_config_value([infdb.get_toolname(), "tech_parameters", "vertex", "cost_heat"])
    tech_vertex_cap_source = infdb.get_config_value([infdb.get_toolname(), "tech_parameters", "vertex", "cap_source"])


    format_params = {
        "ags": ags,
        "input_schema": input_schema,
        "input_table": input_table,
        "output_schema": output_schema,
        "output_table": output_table,
        "edge_table": edge_table,
        "vertex_table": vertex_table,
        "id_prefix": int(ags) * 10 ** id_synthesis_ags_offset,

        # flatten the nested config values       
        "tech_edge_cnct_quota": tech_edge_cnct_quota,
        "tech_edge_pipe_exist": tech_edge_pipe_exist,
        "tech_edge_cap_max": tech_edge_cap_max,
        "tech_edge_must_build": tech_edge_must_build,

        "tech_vertex_cost_heat": tech_vertex_cost_heat,
        "tech_vertex_cap_source": tech_vertex_cap_source
    }


        # log.info("Running SQL scripts ...")
        # format_params = {
        #     "ags": ags,
        #     "buildings_to_streets_schema": infdb.get_config_value(
        #         [infdb.get_toolname(), "data", "input", "buildings-to-streets", "schema"]
        #     ),
        #     "buildings_to_streets_table": infdb.get_config_value(
        #         [infdb.get_toolname(), "data", "input", "buildings-to-streets", "table"]
        #     ),
        #     "buildings_to_streets_building_id_column": infdb.get_config_value(
        #         [infdb.get_toolname(), "data", "input", "buildings-to-streets", "id-building-column"]
        #     ),
        #     "buildings_to_streets_ways_id_column": infdb.get_config_value(
        #         [infdb.get_toolname(), "data", "input", "buildings-to-streets", "id-ways-column"]
        #     ),

        #     "streets_schema": infdb.get_config_value([infdb.get_toolname(), "data", "input", "streets", "schema"]),
        #     "streets_table": infdb.get_config_value([infdb.get_toolname(), "data", "input", "streets", "table"]),
        #     "streets_id_expr": streets_id_expr,
        #     "streets_geom": infdb.get_config_value([infdb.get_toolname(), "data", "input", "streets", "geom-column"]),
        #     "heat_demand_schema": infdb.get_config_value(
        #         [infdb.get_toolname(), "data", "input", "heat-demand", "schema"]
        #     ),
        #     "heat_demand_table": infdb.get_config_value(
        #         [infdb.get_toolname(), "data", "input", "heat-demand", "table"]
        #     ),
        #     "heat_demand_id_expr": heat_demand_id_expr,
        #     "heat_demand_geom": infdb.get_config_value(
        #         [infdb.get_toolname(), "data", "input", "heat-demand", "geom-column"]
        #     ),
        #     "heat_demand_column": f'"{
        #         infdb.get_config_value([infdb.get_toolname(), "data", "input", "heat-demand", "heat-demand-column"])
        #     }"',
        #     "output_schema": infdb.get_config_value([infdb.get_toolname(), "data", "output", "schema"]),
        #     "output_table": infdb.get_config_value([infdb.get_toolname(), "data", "output", "table"]), 
        #     "tool_name": infdb.get_toolname(),
        #     "process_id": os.getpid(),
            
        # }
    SQL_DIR = os.path.join("sql")  # add subfolders here if needed ("sql/subfolder")
    infdb.connect().execute_sql_files(SQL_DIR, format_params=format_params)


    return

    # Ensure source and target columns exist on the edge table
    # (required before pgr_extractVertices can work)
    # cur.execute_query(f"""
    #     ALTER TABLE {edge_table} ADD COLUMN IF NOT EXISTS source integer;
    #     ALTER TABLE {edge_table} ADD COLUMN IF NOT EXISTS target integer;
    # """)

    with infdb.connect() as conn:
        # Drop existing tables table if they exist
        # conn.execute_query(f"DROP TABLE IF EXISTS {output_schema}.{edge_table} CASCADE;")
        # conn.execute_query(f"DROP TABLE IF EXISTS {output_schema}.{vertex_table} CASCADE;")

        conn.execute_query(f"DELETE FROM {output_schema}.{edge_table} WHERE ags={ags}")
        conn.execute_query(f"DELETE FROM {output_schema}.{vertex_table} WHERE ags={ags}")
        

        # Step 0: Create vertex table from linear_heat_density
        conn.execute_query(f"""
            CREATE TABLE {output_schema}.{edge_table} AS
            SELECT
                row_number() OVER () as id,
                -- {input_schema}.{input_table}.street_id as id,
                '{ags}' as ags,
                total_heat_demand, total_pmax as peak,
                street_length,
                {tech_parameters["edge"]["cnct_quota"]} as cnct_quota,
                {tech_parameters["edge"]["pipe_exist"]} as pipe_exist,
                {tech_parameters["edge"]["cap_max"]} as cap_max,
                {tech_parameters["edge"]["must_build"]} as must_build,
                geom,
                CAST(NULL as INTEGER) as source,
                CAST(NULL as INTEGER) as target,
                CAST(NULL as FLOAT) as x1,
                CAST(NULL as FLOAT) as y1,
                CAST(NULL as FLOAT) as x2,
                CAST(NULL as FLOAT) as y2
            FROM {input_schema}.{input_table};
        """)


        # Step 1: Create the vertices table using pgr_extractVertices
        conn.execute_query(f"""
            CREATE TABLE {output_schema}.{vertex_table} AS
            SELECT id, '{ags}' as ags, 0 as init, 0 as capacity,
            0 as cost_heat,
            geom, in_edges, out_edges, x, y
            FROM pgr_extractVertices('SELECT id, geom FROM {output_schema}.{edge_table} ORDER BY id');
        """)

        # Add primary key for performance
        conn.execute_query(f"""
            ALTER TABLE {output_schema}.{vertex_table} ADD PRIMARY KEY (id);
        """)

        # Create spatial index on vertices for faster lookups
        conn.execute_query(f"""
            CREATE INDEX {vertex_table}_geom_idx ON {output_schema}.{vertex_table} USING GIST (geom);
        """)

        # Step 2: Update source nodes - link start of each edge to matching vertex
        conn.execute_query(f"""
            WITH
            out_going AS (
                SELECT id AS vid, unnest(out_edges) AS eid, x, y
                FROM {output_schema}.{vertex_table}
            )
            UPDATE {output_schema}.{edge_table}
            SET source = vid, x1 = x, y1 = y
            FROM out_going WHERE id = eid;
        """)

        # Step 3: Update target nodes - link end of each edge to matching vertex
        conn.execute_query(f"""
            WITH
            in_coming AS (
                SELECT id AS vid, unnest(in_edges) AS eid, x, y
                FROM {output_schema}.{vertex_table}
            )
            UPDATE {output_schema}.{edge_table}
            SET target = vid, x2 = x, y2 = y
            FROM in_coming WHERE id = eid;
        """)

        conn.execute_query(f"""
        WITH weighted_coords AS (
            -- 1. Mathematically calculate the weighted X and Y coordinates
            SELECT 
                SUM(ST_X(ST_Centroid(geom)) * total_heat_demand) / NULLIF(SUM(total_heat_demand), 0) AS w_x,
                SUM(ST_Y(ST_Centroid(geom)) * total_heat_demand) / NULLIF(SUM(total_heat_demand), 0) AS w_y,
                MAX(ST_SRID(geom)) AS srid 
            FROM linear_heat_density.linear_heat_density
            WHERE total_heat_demand > 0 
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
            CROSS JOIN weighted_center c
            ORDER BY s.geom <-> c.center_point
            LIMIT 1
        ),
        insert_center_node AS (
            -- 4. Insert the new node using SELECT to grab variables from the CTEs
            -- TODO: Replace these column names with your actual dhmin.nodes schema
            INSERT INTO dhmin.nodes (id, ags, init, capacity, cost_heat, geom, in_edges, out_edges, x, y)
            SELECT 
                999999,                -- Assuming 0 is the hardcoded ID for your center point
                '{ags}',            -- Your Python variable interpolation
                1,                -- init
                {tech_parameters["vertex"]["cap_source"]},
                {tech_parameters["vertex"]["cost_heat"]},
                c.center_point, 
                ARRAY[]::BIGINT[],                     -- Empty array of BIGINTs for in_edges
                ARRAY[888888]::BIGINT[],   -- Array containing the nearest node ID
                c.w_x, 
                c.w_y
            FROM weighted_center c
            CROSS JOIN closest_node cn
            RETURNING id
        ),
        insert_edge AS (
            -- 5. Insert the new edge (wrapped in a CTE so we can chain the UPDATE)
            INSERT INTO dhmin.edges (
                id, ags, total_heat_demand, peak, street_length, cnct_quota, pipe_exist, cap_max, must_build, geom, 
                source, target, x1, y1, x2, y2
            )
            SELECT
                888888, 
                '{ags}',
                0,                                                 
                0,                                                 
                cn.distance_to_center,
                0,
                0,
                {tech_parameters["vertex"]["cap_source"]},
                0,
                ST_MakeLine(c.center_point, cn.closest_node_geom), 
                999999,                                                 
                cn.closest_node_id,                                
                c.w_x,                                             
                c.w_y,                                             
                ST_X(cn.closest_node_geom),                        
                ST_Y(cn.closest_node_geom)                         
            FROM weighted_center c
            CROSS JOIN closest_node cn
            RETURNING ags -- Just returning a dummy value to satisfy the CTE syntax
        )
        -- 6. Update the closest node to include the new center node (0) in its in_edges array
        UPDATE dhmin.nodes n
        SET in_edges = array_append(n.in_edges, 888888::BIGINT)
        FROM closest_node cn
        WHERE n.id = cn.closest_node_id;
        """)

        # Create indexes on source and target for routing performance
        conn.execute_query(f"""
            CREATE INDEX IF NOT EXISTS {edge_table}_source_idx ON {output_schema}.{edge_table} (source);
            CREATE INDEX IF NOT EXISTS {edge_table}_target_idx ON {output_schema}.{edge_table} (target);
        """)

        # Temporary Fix: Remove duplicate routes between Nodes
        conn.execute_query(f"""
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
                AND e1.id > e2.id;
        """)

        # Expose vertices table through a session-local view for easier downstream queries
        conn.execute_query(
            f"CREATE TEMP VIEW ways_tem_vertices_pgr AS SELECT * FROM {output_schema}.{vertex_table}"
        )