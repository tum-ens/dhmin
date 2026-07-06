from . import dhmin
import geopandas as gpd
from pyomo.opt.base import SolverFactory
import pyomo.environ as pe
import os

from . import dhmin

# config
#params = {'r_heat':0.07} # only specify changed values
# timesteps = [(1600,.8),(1040,.5)] # list of (duration [hours], scaling_factor) tuples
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
    output_table = infdb.get_config_value([infdb.get_toolname(), "data", "output_table"])
    # ags = "09780139" # Sonthofen
    ags = infdb.get_env_variable("AGS")
    # log.error(type(ags))
    # log.error(ags)

    # read vertices and edges from shapefiles
    vertex_table = infdb.get_config_value([infdb.get_toolname(), "data", "vertex_table"])
    sql = f"SELECT * FROM {output_schema}.{vertex_table} WHERE AGS = '{ags}'"
    vertex = gpd.read_postgis(sql, engine)
    vertex.rename(inplace=True, columns={"id": "Vertex"})
    # vertex = gpd.read_file("shp/mnl/vertex.shp")  # for testing without database

    edge_table = infdb.get_config_value([infdb.get_toolname(), "data", "edge_table"])
    sql = f"SELECT * FROM {output_schema}.{edge_table} WHERE AGS = '{ags}'"
    edge = gpd.read_postgis(sql, engine)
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

    # log.debug(edge.head())

    # log.error(edge.columns.values)
    # log.error(vertex.columns.values)
    # log.error(edge.shape)
    # log.error(vertex.shape)

    # set indices to agree with Excel format
    vertex.set_index("Vertex", inplace=True)
    edge.set_index(['Vertex1', 'Vertex2'], inplace = True)


    # at this point, rundh.py, rundhshp.py and rundhsql.py work identically!
    # dhmin.create_model must not rely on vertex/edge DataFrames to contain any
    # geometry information

    # get model
    prob = dhmin.create_model(infdb, vertex, edge)
    
    # create solver instance
    # solver = SolverFactory('appsi_highs')   # gurobi
    solver = SolverFactory('gurobi')   # gurobi
    
    # solver interface (GLPK)
    result = solver.solve(prob, timelimit=66660, tee=True)
    #prob.solutions.load_from(result)

    # use special-purpose function to plot power flows (works unchanged!)
    #dhmintools.plot_flows_min(prob)

    # read time-independent variable values to DataFrames')
    Pmax_df = dhmin.extract_variable_values(prob, 'Pmax')
    x_df = dhmin.extract_variable_values(prob, 'x')

    # log.error(Pmax_df)
    # log.error(edge.index)

    # join optimal capacities with edge for geometry
    edge_w_caps = edge.join(Pmax_df)
    edge_w_caps = edge_w_caps.join(x_df)

    log.error(edge_w_caps.info)

    # edge_w_caps.to_sql("other_results", engine, schema=output_schema, if_exists="replace")

    result_df = edge_w_caps[["Pmax", "x", "ags", "geom"]]

    # Save edge with joined capacities to PostGIS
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

    # result_df.to_sql("edge_results", engine, schema=output_schema, if_exists="replace")
