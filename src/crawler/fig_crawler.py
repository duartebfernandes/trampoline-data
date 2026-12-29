from src.utils.crawler_utils import CrawlerUtils

from playwright.sync_api import Locator
from pathlib import Path
from urllib.parse import urljoin, urlparse, parse_qs
import re

class FIGCrawler():
  def __init__(self):
    """Initialize FIG configuration and empty browser and competition state.

    Args:
        None. Configuration values and state are initialized internally.
    """
    self.crawler_utils = CrawlerUtils()

    
  #Present all the dropdown filters for the discipline
  def find_crawler_options(self, fig_url: str) -> Locator:
    """Open the FIG events page and locate its filter dropdowns.

    Args:
        None. Uses the instance URL and stores Playwright, browser, page,
        and dropdown locator objects on this crawler.

    Returns:
        Locator: The page select elements.
    """

    self.crawler_utils.start_browser()
    self.crawler_utils.open_web_page(fig_url)

    #Find all dropdown filters
    dropdowns = self.crawler_utils.search_locator("select")

    print(f"Found {dropdowns.count()} dropdowns")
    
    return dropdowns 

  def select_trampoline_option(self, dropdowns: Locator) -> None:
    """Find and store the Trampoline & Tumbling option in the dropdowns.

    Args:
        None. Reads dropdowns previously stored on this crawler.

    Raises:
        Exception: If the matching discipline option cannot be found.
    """

    #Identify the dropdown containing Trampoline & Tumbling
    for i in range(dropdowns.count()):
      dropdown = dropdowns.nth(i)

      options = dropdown.locator("option").all_text_contents()

      matching_options = [option.strip() for option in options if "trampoline" in option.lower() and "tumbling" in option.lower()]

      if matching_options:
        discipline_dropdown = dropdown
        selected_option = matching_options[0]
        print(f"\nFound discipline: {selected_option}")
        break

    if discipline_dropdown is None:
      raise Exception("Could not find Trampoline & Tumbling option")

    #Select Trampoline & Tumbling
    discipline_dropdown.select_option(label=selected_option)

    #Click Filter
    self.crawler_utils.click_filter()

    #Wait for updated results
    self.crawler_utils.wait_load_state()

    #Keep browser open for inspection
    self.crawler_utils.wait_timeout()

  def extract_competition_assets(self) -> dict:
    """Collect event and PDF asset links from the filtered competition rows.

    Args:
        None. Reads the current page and stores eligible link pairs in
        competition_links_all.
    """

    competition_links_all = {}

    rows = self.crawler_utils.search_locator("tr")

    #Iterate over all the webpage rows in order to find the specific desired assets
    for i in range(rows.count()):
      row = rows.nth(i)
      links = row.locator("a")

      event_id = None
      file_id = None

      for j in range(links.count()):
        link = links.nth(j)
        href = link.get_attribute("href")

        if not href:
          continue

        #Find the competition link
        if "../events/results.php?idEvent=" in href:
          params = parse_qs(urlparse(href).query)
          event_id = params.get("idEvent", [None])[0]
          competition_url = urljoin(self.crawler_utils.page.url, f'detail.php?id={event_id}')

        #Find the PDF asset
        elif "asset.php" in href:
          params = parse_qs(urlparse(href).query)
          file_id = params.get("id", [None])[0]
          assert_url = urljoin(self.crawler_utils.page.url, href)

      #Only keep competitions with BOTH links
      if event_id and file_id and file_id.startswith("fidb_"):
        competition_links_all[event_id] = {"file_id": file_id, "competition_url": competition_url, "assert_url": assert_url}
              
    print(f"\nEligible competitions found: {len(competition_links_all)}")

    return competition_links_all

  def extract_competition_information(self, competition_links_all: dict, download_dir: str) -> dict:
    """Read competition details, retain senior events, and download result PDFs.

    Args:
        None. Processes competition entries in competition_links_all, adds
        senior event metadata to competition_links_seniors, and saves PDFs.
    """

    competition_links_seniors = {}

    download_dir = Path(download_dir)
    download_dir.mkdir(parents=True, exist_ok=True)

    #Iterate all the competition links in order to save competition information and pdf file
    for competition_id, competition_info in competition_links_all.items():
      self.crawler_utils.open_web_page(competition_info["competition_url"])

      #Extract page text
      page_text = self.crawler_utils.search_locator("body").inner_text()

      #Competition name
      comp_name = self.crawler_utils.search_locator("h1").evaluate("(el) => el.previousElementSibling?.textContent.trim()")

      #Exclude Junior and World Age Group competitions
      if not re.search(r"junior|age group", comp_name, re.IGNORECASE):
        print(f"\nProcessing: {comp_name}")
        competition_links_seniors[competition_id] = competition_info

        competition_links_seniors[competition_id]['name'] = comp_name
      
        #City
        competition_links_seniors[competition_id]['city'] = self.crawler_utils.search_locator("h1").first.inner_text().strip()

        #Event dates
        page_text = self.crawler_utils.search_locator("body").inner_text()

        date_match = re.search(
            r"Event dates\s+"
            r"(\d{2}/\d{2}/\d{4}\s*-\s*\d{2}/\d{2}/\d{4})",
            page_text,
            re.IGNORECASE
        )

        dates = date_match.group(1).split('-') if date_match else None

        competition_links_seniors[competition_id]["date_start"] = dates[0].strip() if dates else None
        competition_links_seniors[competition_id]["date_end"] = dates[1].strip() if dates else None

        #close competition page
        self.crawler_utils.close_page()

        #Save files in a temporary folder
        filename = re.sub(r'[\\/*?:"<>|]', "_", comp_name).strip() + f'_{competition_id}.pdf'
        file_path = download_dir / filename
        
        self.crawler_utils.download_file(competition_links_seniors[competition_id]['assert_url'], file_path)
        
        competition_links_seniors[competition_id]['filename'] = filename

        print(f"Downloaded: {file_path}")
      else:
        #close competition page
        self.crawler_utils.close_page()

    return competition_links_seniors

  def close_browser(self):
    self.crawler_utils.close_browser()
