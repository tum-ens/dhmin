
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

    input_schema = infdb.get_config_value([infdb.get_toolname(), "data", "input_schema"])
    input_table = infdb.get_config_value([infdb.get_toolname(), "data", "input_table"])
    output_schema = infdb.get_config_value([infdb.get_toolname(), "data", "output_schema"])
    edge_table = infdb.get_config_value([infdb.get_toolname(), "data", "edge_table"])
    vertex_table = infdb.get_config_value([infdb.get_toolname(), "data", "vertex_table"])
    ags = infdb.get_env_variable("AGS")

    # Ensure source and target columns exist on the edge table
    # (required before pgr_extractVertices can work)
    # cur.execute_query(f"""
    #     ALTER TABLE {edge_table} ADD COLUMN IF NOT EXISTS source integer;
    #     ALTER TABLE {edge_table} ADD COLUMN IF NOT EXISTS target integer;
    # """)

    with infdb.connect() as conn:
        # Drop existing tables table if they exist
        conn.execute_query(f"DROP TABLE IF EXISTS {output_schema}.{edge_table} CASCADE;")
        conn.execute_query(f"DROP TABLE IF EXISTS {output_schema}.{vertex_table} CASCADE;")

        # Step 0: Create vertex table from linear_heat_density
        conn.execute_query(f"""
            CREATE TABLE {output_schema}.{edge_table} AS
            SELECT
                row_number() OVER () as id,
                {ags} as ags, total_heat_demand, street_length, geom,
                CAST(NULL as INTEGER) as source,
                CAST(NULL as INTEGER) as target,
                CAST(NULL as FLOAT) as x1,
                CAST(NULL as FLOAT) as x2,
                CAST(NULL as FLOAT) as y1,
                CAST(NULL as FLOAT) as y2
            FROM {input_schema}.{input_table};
        """)


        # Step 1: Create the vertices table using pgr_extractVertices
        conn.execute_query(f"""
            CREATE TABLE {output_schema}.{vertex_table} AS
            SELECT id, '{ags}' as ags, geom, in_edges, out_edges, x, y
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