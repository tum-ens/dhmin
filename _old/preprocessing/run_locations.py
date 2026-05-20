import os
import pandas as pd
import numpy as np
from datetime import datetime
import multiprocessing as mp
from GAB import log
from GAB import Plot
import run
import shutil
from GAB import report as rp

# Parameters
maxNumOfProcesses = 20
filepath = "../../GAB"

# Create new folder with date and time for each run
dt_string = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")  # datetime object containing current date and time
dt_string = "all-updated-parameters9" # uncomment to fixed folder
path_results = os.path.join(filepath, "results", dt_string)  # uncomment to stick to the same folder
if not os.path.exists(path_results):
    os.makedirs(path_results)

logger = log.get_logger(os.path.join(path_results, "log.log"))
logger.info("------------Started ---------------")

cities = pd.read_csv("GAB/Input/bavaria_cities.csv", sep=";")
locations = cities["Stadt/Gemeinde"]#.iloc[::-1]
# locations = ["Sonthofen"]   # , "Kempten"
# locations = ["Kempten"]
# locations = ["Friedberg"]
# locations = "München"

if __name__ == "__main__":

    # #folders = ["buildings", "HeatDemand", "Streetnetwork"]
    # folders = ["buildings", "HeatDemand"]
    # for location in locations:
    #     location_folder = location.replace(" (", "-").replace(")", "").replace(" ", "-")
    #     for folder in folders:
    #         path = os.path.join(filepath, folder, location_folder)
    #         # print(path)
    #         if os.path.exists(path):
    #             shutil.rmtree(path, ignore_errors=False)
    #             print("deleted: " + path)
    # print("Deleted old folders!")

    # Loop over each sublocation within this country
    numOfProcesses = min(maxNumOfProcesses, len(locations))
    list = np.array_split(locations, numOfProcesses)
    processes = []  # Store all single process of multiprocessing
    for i in range(numOfProcesses):
        sublocations_toDo = list[i]
        p = mp.Process(target=run.run_location, args=(sublocations_toDo, filepath, path_results, logger))
        processes.append(p)

    logger.debug('Starting processes for synfuel computation')
    for p in processes:
        p.start()  # Start all single processes
    logger.info('All processes started')

    for p in processes:
        p.join()  # Wait until all processes are finished
    logger.info('All processes finished')

    # except:
    #     logger.error("Error!")
    #     logger.error(traceback.format_exc())
    #     # sys.exit()  # for debuging

    Plot.copy_all_pics(path_results, os.path.join(path_results, "_pics"), logger)
    Plot.merge_all(path_results, logger)
    
    Plot.plot("merged", os.path.join(path_results, "_merged"), plot=False, show_buildings=False)
    
    rp.report(os.path.join(path_results, "_merged"), logger)

    logger.info("Sucessfully finished!")

