import os
# NOTE: Intermediate implementation; will be moved to dhmintools.py.

TOPOLOGY_BUILD_LOCK_KEY = "dhmin.build_pgr_network_topology"

def build_pgr_network_topology(infdb) -> None:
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
    SQL_DIR = os.path.join("sql")  # add subfolders here if needed ("sql/subfolder")

    # The SQL files include shared DDL (CREATE/ALTER TABLE and CREATE INDEX). When
    # several AGS runs start in parallel, PostgreSQL can deadlock while those
    # statements compete for AccessExclusiveLock on the same dhmin tables. A session
    # advisory lock keeps topology preparation serialized while the solver stage can
    # still run concurrently after the lock is released.
    log = infdb.get_logger()
    with infdb.connect() as client:
        log.info("Waiting for topology build lock...")
        client.execute_query(
            "SELECT pg_advisory_lock(hashtext(%s))",
            (TOPOLOGY_BUILD_LOCK_KEY,),
        )
        log.info("Acquired topology build lock")
        try:
            client.execute_sql_files(SQL_DIR, format_params=format_params)
        finally:
            client.execute_query(
                "SELECT pg_advisory_unlock(hashtext(%s))",
                (TOPOLOGY_BUILD_LOCK_KEY,),
            )
            log.info("Released topology build lock")

    return
