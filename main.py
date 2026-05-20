"""
Main entry point for the dhmin tool.
Handles InfDB initialization, database connection, logging, and demo execution.
"""

# Import packages
import os
from infdb import InfDB
from src import rundhsql, demo


def main():
    """
    Initializes InfDB handler, sets up logging, connects to the database,
    and runs the demo function. Handles exceptions and logs errors.
    """

    # Initialize InfDB handler
    infdb = InfDB(tool_name="dhmin", config_path="../configs/config-dhmin.yml")
    ags = infdb.get_env_variable("AGS")

    # Start message
    log = infdb.get_logger()
    log.info(f"Starting {infdb.get_toolname()} tool")
    log.info("AGS environment variable: %s", ags)

    try:
        # ===========================================================
        # Start your added python code in folder "src"
        # ===========================================================
        log.info("Running dhmin ...")
        rundhsql.run_dhmin(infdb)

        # ===========================================================
        # Start your added sql scripts in folder "sql"
        # ===========================================================
        log.info("Running SQL scripts ...")
        format_params = {
            "input_schema": infdb.get_config_value([infdb.get_toolname(), "data", "input_schema"]),
            "output_schema": infdb.get_config_value([infdb.get_toolname(), "data", "output_schema"]),
        }
        SQL_DIR = os.path.join("sql")  # add subfolders here if needed ("sql/subfolder")
        infdb.connect().execute_sql_files(SQL_DIR, format_params=format_params)

        infdb.stop_logger()

    except Exception as e:
        log.error(f"Something went wrong: {str(e)}")
        infdb.stop_logger()
        raise e


if __name__ == "__main__":
    main()
