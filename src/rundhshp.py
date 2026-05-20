import tools.dhmin.src.dhmin as dhmin
import geopandas as gpd
from pyomo.opt.base import SolverFactory
import pyomo.environ as pe

# config
vertex_file = 'shp/mnl/vertex.shp'
edge_file = 'shp/mnl/edge.shp'
params = {'r_heat':0.07} # only specify changed values
timesteps = [(1600,.8),(1040,.5)] # list of (duration [hours], scaling_factor) tuples
                              # annual fulload hours = sum(t, duration[t]*sf[t]) = 1800
     
# read vertices and edges from shapefiles
vertex = gpd.read_file(vertex_file)
edge = gpd.read_file(edge_file)
# set indices to agree with Excel format
edge.set_index(['Vertex1', 'Vertex2'], inplace = True)
vertex.set_index("Vertex", inplace=True)

# at this point, rundh.py and rundhshp.py work identically!
# dhmin.create_model must not rely on vertex/edge DataFrames to contain any
# geometry information

# get model
prob = dhmin.create_model(vertex, edge, params, timesteps)
# create solver instance
solver = SolverFactory('appsi_highs')   # gurobi
# solver interface (GLPK)
result = solver.solve(prob, timelimit=30, tee=True)
#prob.solutions.load_from(result)

# use special-purpose function to plot power flows (works unchanged!)
#dhmintools.plot_flows_min(prob)

# read time-independent variable values to DataFrames')
Pmax_df = dhmin.extract_variable_values(prob, 'Pmax')
x_df = dhmin.extract_variable_values(prob, 'x')

# join optimal capacities with edge for geometry
edge_w_caps = edge.join(Pmax_df)
edge_w_caps = edge_w_caps.join(x_df)

# Save edge with joined capacities to shapefile
edge_w_caps.to_file('shp/mnl/edge_w_caps.shp')
