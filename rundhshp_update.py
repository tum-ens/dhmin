# -*- coding: utf-8 -*-
import dhmin_update as dhmin
# import dhmintools
import geopandas
import pyomo.environ
from pyomo.opt.base import SolverFactory
from pathlib import Path
import os

current_path = os.getcwd()
# config
vertex_file = os.path.join(current_path, 'Streetnetwork', 'Gersthofen', 'vertices_filled.shp')
edge_file = os.path.join(current_path, 'Streetnetwork', 'Gersthofen', 'edges_filled_mod.shp')

params = {'r_heat':0.10, # only specify changed values
          'a': 100/100}  # actual connection rate

# timesteps = [] # default timesteps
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

# Location of excess heat plant in case study
# vertex.loc[298, ['init', 'capacity', 'cost_heat']] = [1, 1863888.89, 0.01] # Kaufbeuren
# vertex.loc[170, ['init', 'capacity', 'cost_heat']] = [1, 597083.33, 0.01] # Gersthofen

# get model
# create instance
prob = dhmin.create_model(vertex, edge, params)
solver = SolverFactory('gurobi')

# reference with list of option names
# http://www.gurobi.com/documentation/5.6/reference-manual/parameters
# optim.set_options("logfile={}".format(logfile))
# optim.set_options("NumericFocus=3")
# optim.set_options("Crossover=0")
# solver.set_options("Method=4") # ohne method concurrent optimization
# solver.set_options("BarConvTol=1e-7")
# solver.set_options("Threads=4")
solver.set_options("timelimit=1000")  # seconds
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

# export to file
edge_file_path = Path(edge_file).parent
edge_w_caps.to_file(edge_file_path / 'edge_w_caps.shp')