# -*- coding: utf-8 -*-
import dhmin_update as dhmin
# import dhmintools
import geopandas
import pyomo.environ
from pyomo.opt.base import SolverFactory
import psycopg2 as pg
from psycopg2 import sql
import pandas as pd
from pathlib import Path
import os


# This code use the street network dataset
# fetch the envelop data from postgresql database and run dhmin for every row in table envelop
# write the optimal connection rate to database after every iteration
class PgReaderWriter:

    def __init__(self):
        self.database = "Test_DH"
        self.user = "postgres"
        self.password = "TUMMA2024"
        self.conn = pg.connect(database=self.database, user=self.user, password=self.password, client_encoding='UTF8')

        self.cur = self.conn.cursor()
        print("PgReaderWriter is constructed. ")

    def __del__(self):
        self.cur.close()
        self.conn.close()
        print('PgReaderWriter closed.')

    def fetch_envelop(self):
        # query DH data from final_dataset
        query = """
                    SELECT ogc_fid, file_path, file_size, "actual connection rate"
                    FROM envelop;
        """

        self.cur.execute(query)

        # fetch data
        data = self.cur.fetchall()

        # convert to Pandas DataFrame
        df = pd.DataFrame(data, columns=["ogc_fid", "file_path", "file_size", "actual connection rate"])
        return df

    def write_result(self, ogc_fid, profit_max_connection_rate):
        query = """
            UPDATE envelop
            SET profit_max_connection_rate = %s * 100
            WHERE ogc_fid = %s;
        """
        self.cur.execute(query, (profit_max_connection_rate, ogc_fid))
        self.conn.commit()
        print("Updated ogc_fid {} with profit_max_connection_rate {}".format(ogc_fid, profit_max_connection_rate))


# same as rundhshp_update.py
def rundhshp(file_path, a):
    # config
    vertex_file = os.path.join(file_path, 'vertices_filled.shp')
    edge_file = os.path.join(file_path, 'edges_filled.shp')

    params = {'r_heat': 0.10,
              'a': a,}  # only specify changed values
    # timesteps = []
    # timesteps = [(1600,.8),(1040,.5)] # list of (duration [hours], scaling_factor) tuples
    # annual fulload hours = sum(t, duration[t]*sf[t]) = 1800

    # read vertices and edges from shapefiles...
    vertex = geopandas.read_file(vertex_file)
    edge = geopandas.read_file(edge_file)

    edge.rename(columns={'H_peak': 'peak'}, inplace=True)
    vertex.rename(columns={'inst_cap': 'capacity'}, inplace=True)

    # p = 0.5  # potential connection rate
    # edge['H_annual'] *= p
    # edge['peak'] *= p

    edge['edge'] = edge['vertex1'].astype(str) + edge['vertex2'].astype(str)

    # ... and set indices to agree with Excel format
    vertex.set_index(['vertex'], inplace=True)
    edge.set_index(['edge', 'vertex1', 'vertex2'], inplace=True)

    # get model
    # create instance
    prob = dhmin.create_model(vertex, edge, params)
    solver = SolverFactory('gurobi')

    # reference with list of option names
    # http://www.gurobi.com/documentation/5.6/reference-manual/parameters
    # optim.set_options("logfile={}".format(logfile))
    # optim.set_options("NumericFocus=3")
    # optim.set_options("Crossover=0")
    # optim.set_options("Method=2") # ohne method concurrent optimization
    # solver.set_options("BarConvTol=1e-7")
    # solver.set_options("Threads=8")
    solver.set_options("timelimit=100")  # seconds
    solver.set_options("mipgap=1e-4")  # default = 1e-4


    result = solver.solve(prob, tee=True)
    prob.solutions.load_from(result)

    # read time-independent variable values to DataFrame
    # (list all variables using dhmin.list_entities(instance, 'variables')
    caps = dhmin.get_entities(prob, ['Pmax', 'x'])
    costs = dhmin.get_entity(prob, 'costs')

    Q = dhmin.get_entity(prob, 'Q')
    profit_max_connection_rate = dhmin.get_entity(prob, 'Q') / edge['peak'].sum()

    # remove Edge from index, so that edge and caps are both indexed on
    # (vertex, vertex) tuples, i.e. their indices match for identical edges
    edge.reset_index('edge', inplace=True)

    # change index names to 'Vertex1', 'Vertex2' from auto-inferred labels
    # 'vertex','vertex_'
    caps.index.names = list(edge.index.names)

    # join optimal capacities with edge for geometry
    edge_w_caps = edge.join(caps)

    edge_file_path = Path(edge_file).parent
    export_path = os.path.join(edge_file_path, 'edge_w_caps_r=a.shp')
    edge_w_caps.to_file(export_path)
    return profit_max_connection_rate['Q'].max()


pgr = PgReaderWriter()
file_list = pgr.fetch_envelop()


for index, row in file_list.iterrows():
    file_path = row['file_path']
    ogc_fid = row['ogc_fid']
    file_size = row['file_size']

    # with a=1 the constraint max_connection_rate_rule is deactivated
    a = 1
    # a = row["actual connection rate"]

    if 0 < file_size:
        try:
            print("----------------------------------")
            print("Start optimization with dhmin with file path {} (size: {} bytes).".format(file_path, file_size))
            profit_max_connection_rate = rundhshp(file_path, a)

            # Write the result back to the database
            pgr.write_result(ogc_fid, profit_max_connection_rate)
        except Exception as e:
            print("Error processing file {}: {}".format(file_path, e))
    else:
        print("File {} (size: {} bytes) skipped.".format(file_path, file_size))

print("Done!")
