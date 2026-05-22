
# NOTE: Intermediate implementation; will be moved to dhmintools.py.

def build_pgr_network_topology(self, ags: int) -> None:
    """Builds the pgRouting-compatible network topology from the updated `ways_tem` table.

    Adopted from pylovo:
    https://github.com/tum-ens/pylovo/blob/a052d34a0680cfb8bc89bf0d952af0688cc5d15b/src/pylovo/database/preprocessing_mixin.py#L725

    This method uses the pgRouting 3.8+ workflow:
    1. pgr_extractVertices(): Extracts unique vertices from edge geometries
    2. UPDATE source: Links start points of edges to vertex IDs
    3. UPDATE target: Links end points of edges to vertex IDs

    This replaces the deprecated pgr_createTopology() function.
    """
    edge_table = f"ways_tem_{ags}"
    vertices_table = f"{edge_table}_vertices_pgr"

    # Ensure source and target columns exist on the edge table
    # (required before pgr_extractVertices can work)
    self.cur.execute(f"""
        ALTER TABLE {edge_table} ADD COLUMN IF NOT EXISTS source integer;
        ALTER TABLE {edge_table} ADD COLUMN IF NOT EXISTS target integer;
    """)

    # Drop existing vertices table if it exists
    self.cur.execute(f"DROP TABLE IF EXISTS {vertices_table} CASCADE;")

    # Step 1: Create the vertices table using pgr_extractVertices
    self.cur.execute(f"""
        CREATE TABLE {vertices_table} AS
        SELECT id, geom
        FROM pgr_extractVertices('SELECT way_id AS id, geom FROM {edge_table} ORDER BY way_id');
    """)

    # Add primary key for performance
    self.cur.execute(f"""
        ALTER TABLE {vertices_table} ADD PRIMARY KEY (id);
    """)

    # Create spatial index on vertices for faster lookups
    self.cur.execute(f"""
        CREATE INDEX {vertices_table}_geom_idx ON {vertices_table} USING GIST (geom);
    """)

    # Step 2: Update source nodes - link start of each edge to matching vertex
    self.cur.execute(f"""
        UPDATE {edge_table} AS e
        SET source = v.id
        FROM {vertices_table} AS v
        WHERE ST_StartPoint(e.geom) = v.geom;
    """)

    # Step 3: Update target nodes - link end of each edge to matching vertex
    self.cur.execute(f"""
        UPDATE {edge_table} AS e
        SET target = v.id
        FROM {vertices_table} AS v
        WHERE ST_EndPoint(e.geom) = v.geom;
    """)

    # Create indexes on source and target for routing performance
    self.cur.execute(f"""
        CREATE INDEX IF NOT EXISTS {edge_table}_source_idx ON {edge_table} (source);
        CREATE INDEX IF NOT EXISTS {edge_table}_target_idx ON {edge_table} (target);
    """)

    # Expose vertices table through a session-local view for easier downstream queries
    self.cur.execute(
        f"CREATE TEMP VIEW ways_tem_vertices_pgr AS SELECT * FROM {vertices_table}"
    )