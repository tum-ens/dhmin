from . import dhmin
import geopandas as gpd
from pyomo.opt.base import SolverFactory
import pyomo.environ as pe
import geoalchemy2
import os

from . import dhmin

# config
params = {'r_heat':0.07} # only specify changed values
timesteps = [(1600,.8),(1040,.5)] # list of (duration [hours], scaling_factor) tuples
                              # annual fulload hours = sum(t, duration[t]*sf[t]) = 1800

def run_dhmin(infdb):

    # Initialize InfDB logger and log start message
    log = infdb.get_logger()
    log.info("run_dhmin()")

    # Create InfDB database engine
    engine = infdb.get_db_engine()

    # Get input schema from config
    input_schema = infdb.get_config_value([infdb.get_toolname(), "data", "input_schema"])
    output_schema = infdb.get_config_value([infdb.get_toolname(), "data", "output_schema"])
    # ags = "09780139" # Sonthofen
    ags = infdb.get_env_variable("AGS")
    log.error(type(ags))
    log.error(ags)

    # read vertices and edges from shapefiles
    vertex_table = infdb.get_config_value([infdb.get_toolname(), "data", "vertex_table"])
    sql = f"SELECT * FROM {output_schema}.{vertex_table} WHERE AGS = '{ags}'"
    vertex = gpd.read_postgis(sql, engine)
    # vertex = gpd.read_file("shp/mnl/vertex.shp")  # for testing without database
    # vertex.rename(inplace=True, columns={"Vertex": "id"})

    edge_table = infdb.get_config_value([infdb.get_toolname(), "data", "edge_table"])
    sql = f"SELECT * FROM {output_schema}.{edge_table} WHERE AGS = '{ags}'"
    edge = gpd.read_postgis(sql, engine)
    # edge = gpd.read_file("shp/mnl/edge.shp")  # for testing without database
    # edge.rename(inplace=True, columns={
    #     "demand": "total_heat_demand",
    #     "Vertex1": "source",
    #     "Vertex2": "target",
    #     "length": "street_length",
    # })
    # edge.rename_geometry("geom", inplace=True)

    # log.debug(edge.head())

    log.error(edge.columns.values)
    log.error(vertex.columns.values)
    # log.error(edge.shape)
    # log.error(vertex.shape)

    log.error(vertex['id'].values)
    log.error(999999 in vertex['id'].values)

    # set indices to agree with Excel format
    edge.set_index(['source', 'target'], inplace = True)
    vertex.set_index("id", inplace=True)

    log.error(999999 in vertex.index)

    # at this point, rundh.py, rundhshp.py and rundhsql.py work identically!
    # dhmin.create_model must not rely on vertex/edge DataFrames to contain any
    # geometry information

    # get model
    prob = dhmin.create_model(infdb, vertex, edge, params, timesteps)
    
    # create solver instance
    solver = SolverFactory('appsi_highs')   # gurobi
    # solver = SolverFactory('gurobi')   # gurobi
    
    # solver interface (GLPK)
    result = solver.solve(prob, timelimit=30, tee=True)
    #prob.solutions.load_from(result)

    # use special-purpose function to plot power flows (works unchanged!)
    #dhmintools.plot_flows_min(prob)

    # read time-independent variable values to DataFrames')
    Pmax_df = dhmin.extract_variable_values(prob, 'Pmax')
    x_df = dhmin.extract_variable_values(prob, 'x')

    log.error(type(Pmax_df))

    # join optimal capacities with edge for geometry
    edge_w_caps = edge.join(Pmax_df)
    edge_w_caps = edge_w_caps.join(x_df)

    # edge_w_caps.to_sql("other_results", engine, schema=output_schema, if_exists="replace")

    result_df = edge_w_caps[["Pmax", "x", "geom"]]
    # result_df = edge_w_caps[["Pmax", "x", "geometry"]]
    
    log.error(edge_w_caps)
    log.error(type(edge_w_caps))
    log.error(type(result_df))
    # Save edge with joined capacities to PostGIS
    result_df.to_postgis("edge_results", engine, schema=output_schema, if_exists="replace")
    # result_df.to_sql("edge_results", engine, schema=output_schema, if_exists="replace")
