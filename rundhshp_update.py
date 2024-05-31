# -*- coding: utf-8 -*-
import dhmin_update as dhmin
# import dhmintools
import geopandas
import pyomo.environ
from pyomo.opt.base import SolverFactory
from pathlib import Path

# config
vertex_file = u'E:/OneDrive - TUM/Semester 4/dhmin/Streetnetwork/München/vertices_filled.shp'
edge_file = u'E:/OneDrive - TUM/Semester 4/dhmin/Streetnetwork/München/edges_filled.shp'
# vertex_file = 'ffb/shp/vertices.shp'
# edge_file = 'ffb/edges_filled.shp'
# vertex_file = 'shp/mnl/vertex.shp'
# edge_file = 'shp/mnl_cp/edge_utf8.shp'
params = {'r_heat':0.07} # only specify changed values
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
# vertex.set_index(['Vertex'], inplace=True)
edge.set_index(['edge', 'vertex1', 'vertex2'], inplace=True)
# edge.set_index(['Edge', 'Vertex1', 'Vertex2'], inplace=True)



# at this point, rundh.py and rundhshp.py work identically!
# dhmin.create_model must not rely on vertex/edge DataFrames to contain any
# geometry information

# get model
# create instance
# solver interface (GLPK)
prob = dhmin.create_model(vertex, edge, params)
# solver = SolverFactory('glpk')
# solver.options["mipgap"] = 0.001
# solver.options['dual'] = None
solver = SolverFactory('gurobi')

# reference with list of option names
# http://www.gurobi.com/documentation/5.6/reference-manual/parameters
# optim.set_options("logfile={}".format(logfile))
# optim.set_options("NumericFocus=3")
# optim.set_options("Crossover=0")
solver.set_options("Method=4") # ohne method concurrent optimization
solver.set_options("BarConvTol=1e-4")
solver.set_options("Threads=4")
solver.set_options("timelimit=10000")  # seconds
solver.set_options("mipgap=1e-3")  # default = 1e-4

# result = solver.solve(prob, timelimit=100, tee=True, )
result = solver.solve(prob, tee=True, )
prob.solutions.load_from(result)

# use special-purpose function to plot power flows (works unchanged!)
# dhmintools.plot_flows_min(prob)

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
# edge_w_caps.to_file('ffb/p=0.5_a=0.2.shp')

# edge_w_caps.to_file('shp/mnl/edge_w_caps.shp')
edge_file_path = Path(edge_file).parent
edge_w_caps.to_file(edge_file_path / 'edge_w_caps_a.shp')