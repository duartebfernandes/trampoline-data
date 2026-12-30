# Databricks notebook source
from pyspark.sql.functions import current_timestamp, lit, regexp_extract, col
from pathlib import Path
import sys


#Go from src/exec_notebooks to the project root
project_root = Path.cwd().parents[2]

#Add the project root to Python's import path
sys.path.insert(0, str(project_root))

from src.utils.db_utils import DatabricksDBUtils

# COMMAND ----------
db_utils = DatabricksDBUtils()

#Job parameters
dbutils.widgets.text("autoloader_volume_path", "")
dbutils.widgets.text("competition_files_volume_path", "")
dbutils.widgets.text("catalog", "")
dbutils.widgets.text("bronze_schema", "")

files_path = dbutils.widgets.get("competition_files_volume_path")
autoloader_path = dbutils.widgets.get("autoloader_volume_path")
checkpoint_path = f'{autoloader_path}/checkpoint'
schema_path = f'{autoloader_path}/schema'

catalog = dbutils.widgets.get("catalog")
schema = dbutils.widgets.get("bronze_schema")

metadata_table = db_utils.table_name(catalog, schema, 'competition_file_metadata')
print(metadata_table)
# COMMAND ----------

#AutoLoader stream definition: including existing file as true because of the first execution, only investigate the pdf files
files_stream = (
    spark.readStream
    .format("cloudFiles")
    .option("cloudFiles.format", "binaryFile")
    .option("cloudFiles.schemaLocation", schema_path)
    .option("cloudFiles.includeExistingFiles", "true")
    .option("pathGlobFilter", "*.pdf")
    .load(autoloader_path)
    )

# COMMAND ----------

#Extract the metadata from each file using the file stream that was created
file_metadata = (
    files_stream
    .select(
        col("path").alias("file_path"),
        regexp_extract(col("path"),  r"([^/]+)$", 1).alias("file_name"),
        col("length").alias("file_size_bytes"),
        col("modificationTime").alias("modification_time"),
        current_timestamp().alias("ingestion_timestamp"),
        lit("PENDING").alias("parsing_status")
    )
)

# COMMAND ----------

#Insert the metadata on the file table. Define the checkpoint location to inform the autoloader where was the las analysed file
query = (
    file_metadata.writeStream
    .format("delta")
    .option("checkpointLocation", checkpoint_path)
    .trigger(availableNow=True)
    .toTable(metadata_table)
)

query.awaitTermination()
