# Databricks notebook source
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import subprocess

# COMMAND ----------

#Go from src/crawler to the project root
project_root = Path.cwd().parents[1]

#Add the project root to Python's import path
sys.path.insert(0, str(project_root))

# COMMAND ----------
from src.crawler.fig_crawler import FIGCrawler
from src.utils.general_utils import save_dict_json

#Job parameters
dbutils.widgets.text("fig_url", "")
dbutils.widgets.text("competition_files_volume_path", "")
dbutils.widgets.text("staging_root", "")
dbutils.widgets.text("run_id", "")

fig_url = dbutils.widgets.get("fig_url")
competition_volume_path = dbutils.widgets.get("competition_files_volume_path")
staging_root = dbutils.widgets.get("staging_root")
run_id = dbutils.widgets.get("run_id")

#Unique directory for this job execution
run_path = f"{staging_root}/{run_id}"

senior_competitions_path = f"{run_path}/senior_competitions.json"
pdf_staging_path = f"{run_path}/pdfs"

# COMMAND ----------

def extract_competitions_info(fig_url):
    crawler = FIGCrawler()

    try:
      #Find dropdowns
      dropdowns = crawler.find_crawler_options(fig_url)

      #Select discipline
      crawler.select_trampoline_option(dropdowns)

      #Extract competition assets
      competition_assets = crawler.extract_competition_assets()

      #Extract competition information and download PDFs
      senior_competitions = crawler.extract_competition_information(competition_assets, pdf_staging_path)

      #Save metadata for Task 2
      save_dict_json(senior_competitions, senior_competitions_path)
    except:
       raise Exception("Could not find download competition PDF files")

    finally:
        crawler.crawler_utils.close_browser()


def main():
  subprocess.run([sys.executable,"-m", "playwright", "install", "chromium"], check=True)
  
  with ThreadPoolExecutor(max_workers=1) as executor:
    future = executor.submit(extract_competitions_info, fig_url)
    future.result()


if __name__ == "__main__":
    main()
