import sys

import geopandas as gpd
import os
from shapely.geometry import LineString
import matplotlib.pyplot as plt
import pandas as pd
import os
import osmnx as ox
import geopandas as gpd
import matplotlib.pyplot as plt
from shapely.geometry import Point

def loadOSM(location, output, logger, border=False):
    # Load OSM data
    # define custom filter (check whether the key "unclassified" improves the result)
    cf_roads = '["highway"~"secondary|tertiary|residential|road"]'

    if border:
        # Load border from shapefile
        polygon = border.to_crs(crs="EPSG:4326")['geometry'].item()
        G = ox.graph_from_polygon(polygon, custom_filter=cf_roads, simplify=False)
    else:
        G = ox.graph_from_place(location, custom_filter=cf_roads, simplify=False)

    G_simplified = ox.simplify_graph(G)
    G_simplified_consolidated = ox.consolidate_intersections(ox.project_graph(G_simplified), tolerance=35, rebuild_graph=True, dead_ends=True, reconnect_edges=True)

    G_simplified_consolidated_stats = ox.basic_stats(G_simplified_consolidated)
    logger.info(G_simplified_consolidated_stats)

    # Save to shapefile
    #ox.save_graph_shapefile(G, filepath=os.path.join(output, "G"))
    #ox.save_graph_shapefile(G_simplified, filepath=os.path.join(output, "G_simple"))
    ox.save_graph_shapefile(G_simplified_consolidated, filepath=os.path.join(output, "G_simple_consolidated"))

    # All streets for reference
    #G_all = ox.graph_from_polygon(polygon, network_type='drive_service', simplify=True) # for reference
    #ox.save_graph_shapefile(G_all, filepath=os.path.join(output, "G_all"))
    #logger.info(ox.basic_stats(G_all))

    # Plot
    #ox.plot_graph(G)
    #ox.plot_graph(G_simplified)
    #ox.plot_graph(G_simplified_consolidated)
    #plt.show()

def filtering(output, building_file, logger):

    # Load edges and nodes
    path = output
    edges = gpd.read_file(os.path.join(path, "G_simple_consolidated", "edges.shp"))
    nodes = gpd.read_file(os.path.join(path, "G_simple_consolidated", "nodes.shp"))

    edges.to_crs(epsg=4326, inplace=True)
    nodes.to_crs(epsg=4326, inplace=True)

    envelop = gpd.GeoDataFrame({"geometry": edges.unary_union.convex_hull, "convex_hull": [1]}, crs=edges.crs)
    envelop.to_file(os.path.join(output, "envelop.shp"))
    buildings = gpd.read_file(building_file, mask=envelop) #replaced: mask=border
    if buildings.empty:
        logger.info("Buildings empty!:" + output)
        sys.exit()
    buildings.to_file(os.path.join(output, "buildings.shp"))

    #envelop.plot(ax=ax)
    #edges.plot(ax=ax, color="red")
    #buildings.to_crs(edges.crs).plot(ax=ax, color="green")
    #plt.show()

    # Filtering
    circles_index = edges.is_ring # circles_index = edges["from"] == edges["to"]
    circles = edges[circles_index]

    # Duplicates
    duplicates_index = edges.duplicated()
    duplicates = edges[duplicates_index]

    # Calculate distance
    edges["length"] = edges.to_crs(edges.estimate_utm_crs()).geometry.length

    # Export
    export_edges = edges.copy()
    export_edges = export_edges[~ export_edges.is_ring] # Exclude closed loops
    export_edges.drop(columns=export_edges.columns.difference(["from", "to", "length", "geometry"]), inplace=True)
    export_edges.rename(columns={"from": "vertex1", "to": "vertex2"}, inplace=True)
    export_edges.drop_duplicates(subset=["vertex1", "vertex2"], inplace=True)
    export_edges["pipe_exist"] = 0
    export_edges["must_build"] = 0
    export_edges["cap_max"] = 0
    export_edges["cnct_quota"] = 1

    counts = pd.concat([export_edges["vertex1"], export_edges["vertex2"]], axis=0).value_counts()
    #counts = counts[counts <= 1]
    #logger.info(counts)

    edges_temp0 = export_edges.set_index(['vertex1', 'vertex2'])
    edges_tmp = edges_temp0.copy().reorder_levels(['vertex2', 'vertex1'])
    cond = edges_temp0.index.isin(edges_tmp.index)
    export_edges = export_edges[~cond]


    export_edges.to_file(os.path.join(output, "edges_filtered.shp"))

    export_nodes = nodes.copy()
    export_nodes.drop(columns=export_nodes.columns.difference(["osmid", "geometry"]), inplace=True)
    export_nodes.rename(columns={"osmid": "vertex"}, inplace=True)
    export_nodes["init"] = 0
    export_nodes["inst_cap"] = 0
    export_nodes["cost_heat"] = 0


    #logger.info(counts[counts == 0])
    #logger.info(export_nodes[~export_nodes["vertex"].isin(pd.concat([export_edges["vertex1"], export_edges["vertex2"]], axis=0))])
    #export_nodes = export_nodes[~export_nodes["vertex"].isin(counts[counts <= 1].index)]
    export_nodes = export_nodes[export_nodes["vertex"].isin(pd.concat([export_edges["vertex1"], export_edges["vertex2"]], axis=0))]

    export_nodes.to_file(os.path.join(output, "vertices_filtered.shp"))

    # Plotting
    #fig, ax = plt.subplots()
    #edges.plot(ax=ax)   # column="length"
    #duplicates.plot(ax=ax, color="red")
    #circles.plot(ax=ax, color="yellow")
    #tt.plot(ax=ax, color="blue")
    #export_nodes.plot(ax=ax)
    #ax.axis("off")
    #plt.show()


    logger.info("done!")

def calc_heat_center(buildings):
    centers = buildings.centroid
    total_demand = buildings["H_annual"].sum()
    center_x = (centers.x * buildings["H_annual"]).sum() / total_demand
    center_y = (centers.y * buildings["H_annual"]).sum() / total_demand
    center = Point(center_x, center_y)
    # print(center)
    # print(center.type)
    return center


def connect(output, heatdemand_path, logger):

    logger.info("Started!")

    # Import
    path = output
    edges = gpd.read_file(os.path.join(path, "edges_filtered.shp"))
    vertices = gpd.read_file(os.path.join(path, "vertices_filtered.shp"))
    buildings = gpd.read_file(os.path.join(heatdemand_path, "results", "buildings_filled.shp"))

    crs = buildings.estimate_utm_crs()
    buildings.to_crs(crs, inplace=True)
    vertices.to_crs(crs, inplace=True)
    edges.to_crs(crs, inplace=True)

    # # Demand
    # floors = 2
    # buildings["area"] = buildings.area
    # buildings["H_annual"] = buildings.area * floors * 100   # kWh/m²
    # buildings["H_peak"] = buildings.area * floors * 0.03    # kW/m²
    # buildings.to_file(os.path.join(output, "buildings_filled.shp"))
    # logger.info("building done!")

    # Set Power plant to center of heat
    center = calc_heat_center(buildings)

    [_, indices] = vertices.sindex.nearest(geometry=center) #return_all=True,, return_distance=True
    vertices.loc[indices, "init"] = 1
    vertices.loc[indices, "inst_cap"] = 9999 * 10 ** 9
    vertices.loc[indices, "cost_heat"] = 0.05
    vertices.to_file(os.path.join(output, "vertices_filled.shp"))

    # Connect heat demand to edges
    [_, edge_indices] = edges.sindex.nearest(buildings.geometry, return_all=False) #return_distance=True,
    buildings_grouped = buildings.groupby(by=edge_indices)
    edges_joined = edges.join(buildings_grouped.sum())
    edges_joined.fillna(0, inplace=True)
    edges_joined["cap_max"] = vertices["inst_cap"].sum()
    edges_joined.drop(columns=['bid'], inplace=True)    # to avoid looging because of long field, to be replaced with PostSQL
    edges_joined = edges_joined.round({'H_annual': 3, "annual_d": 3 })
    edges_joined.to_file(os.path.join(output, "edges_filled.shp"))

    # Plot connection
    logger.info("Start draw lines")

    gdf = gpd.GeoDataFrame()
    gdf['fr_point'] = buildings.centroid.values
    gdf['to_point'] = edges.loc[edge_indices].representative_point().values
    gdf["vertex1"] = edges.loc[edge_indices, "vertex1"].values
    gdf["vertex2"] = edges.loc[edge_indices, "vertex2"].values
    gdf["building"] = buildings["bid"]
    gdf["H_annual"] = buildings["H_annual"]
    gdf["H_peak"] = buildings["H_peak"]
    gdf.geometry = gdf.apply(lambda row: LineString([row['fr_point'], row['to_point']]), axis=1) #Create a linestring column
    gdf.drop(columns=['fr_point', 'to_point'], inplace=True)
    gdf.set_crs(crs, inplace=True)
    gdf = gdf.round({'H_annual': 3, "annual_d": 3 })
    gdf.to_file(os.path.join(output, "lines.shp"))

    # fig, ax = plt.subplots()
    # buildings.plot(ax=ax)
    # edges.plot(ax=ax)
    # vertices.plot(ax=ax)
    # df.plot(ax=ax, color="red")
    #plt.show()
    logger.info("Done!")

    return vertices, edges_joined

def path_location(location):
    location_folder = location.replace(" (", "-").replace(")", "").replace(" ", "-")
    return location_folder