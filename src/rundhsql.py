from . import dhmin
import geopandas as gpd
from pyomo.opt.base import SolverFactory
# import nessecary for gurobi solver
import pyomo.environ as pe

from . import dhmin

def run_dhmin(infdb):

    # Initialize InfDB logger and log start message
    log = infdb.get_logger()
    log.info("run_dhmin()")

    # Create InfDB database engine
    engine = infdb.get_db_engine()

    # read config
    output_schema = infdb.get_config_value([infdb.get_toolname(), "data", "output_schema"])
    output_table = infdb.get_config_value([infdb.get_toolname(), "data", "output_table"])
    solver = infdb.get_config_value([infdb.get_toolname(), "data", "solver"])
    ags = infdb.get_env_variable("AGS")

    # read vertices and edges from either database or shapefiles
    vertex_table = infdb.get_config_value([infdb.get_toolname(), "data", "vertex_table"])
    # ORDER BY id: without it, PostgreSQL returns rows in arbitrary scan order, the Pyomo
    # model is assembled in a different order each run, and under the poor numerical
    # conditioning of the big-M formulation Gurobi then terminates at slightly different
    # "optimal" solutions. Deterministic ordering makes runs bit-identical.
    sql = f"SELECT * FROM {output_schema}.{vertex_table} WHERE AGS = '{ags}' ORDER BY id"
    vertex = gpd.read_postgis(sql, engine)
    vertex.rename(inplace=True, columns={"id": "Vertex"})
    # vertex = gpd.read_file("shp/mnl/vertex.shp")  # for testing without database

    edge_table = infdb.get_config_value([infdb.get_toolname(), "data", "edge_table"])
    sql = f"SELECT * FROM {output_schema}.{edge_table} WHERE AGS = '{ags}' ORDER BY id"
    edge = gpd.read_postgis(sql, engine)

    # rename columns to comply with dhmin expectations
    edge.rename(inplace=True, columns={
        "source": "Vertex1",
        "target": "Vertex2",
        "street_length": "length"
    })
    # edge = gpd.read_file("shp/mnl/edge.shp")  # for testing without database
    # edge.rename(inplace=True, columns={
    #     "demand": "total_heat_demand",
    # })
    # edge.rename_geometry("geom", inplace=True)

    # set indexes for performant retrieval
    vertex.set_index("Vertex", inplace=True)
    edge.set_index(['Vertex1', 'Vertex2'], inplace = True)

    # get model
    prob = dhmin.create_model(infdb, vertex, edge)
    
    # create solver instance
    solver = SolverFactory(solver)     # appsi_highs - free - open source   - slow
                                       # gurobi      - paid - closed source - fast (factor of 10)
                                       #             - (WLS Academic) https://portal.gurobi.com/iam/licenses/request
                                       #              https://gitlab.lrz.de/tum-ens/dhmin/-/blob/infdb_2/compose.yml?ref_type=heads#L15
    
    # Solver options are read from the config (data/solver_options) and passed through
    # to the solver. NOTE: the previously used `timelimit=` keyword was silently ignored
    # by the Gurobi interface (runs exceeded it); options passed via `options=` do reach
    # the solver. A documented MIPGap terminates large instances (e.g., Oberhausen) in
    # minutes instead of branching for hours over a planning-irrelevant final per-mille.
    solver_options = infdb.get_config_value([infdb.get_toolname(), "data", "solver_options"]) or {}
    # "result" variable can be safely ignored - actual results are written in the dhmin model
    result = solver.solve(prob, tee=True, options=solver_options)

    # use special-purpose function to plot power flows (works unchanged!)
    #dhmintools.plot_flows_min(prob)

    # read time-independent variable values to DataFrames')
    Pmax_df = dhmin.extract_variable_values(prob, 'Pmax')
    x_df = dhmin.extract_variable_values(prob, 'x')

    # join optimal capacities with edge for geometry
    edge_w_caps = edge.join(Pmax_df)
    edge_w_caps = edge_w_caps.join(x_df)

    result_df = edge_w_caps[["Pmax", "x", "ags", "geom"]]

    # Save edge with joined capacities to PostGIS
    # Not my proudest patch of code, but when appending to an empty database you get an error.
    try:
        result_df.to_postgis(
            output_table,
            engine,
            schema=output_schema,
            if_exists="append",
            index=False,
        )
    except ValueError as e:
        result_df.to_postgis(
            output_table,
            engine,
            schema=output_schema,
            if_exists="replace",
            index=False,
        )
