from playwright.sync_api import Download, Locator, sync_playwright

class CrawlerUtils():
  def __init__(self):
    """Initialize FIG configuration and empty browser and competition state.

    Args:
        None. Configuration values and state are initialized internally.
    """

    self.playwright = None
    self.browser = None

    self.page = None


  def start_browser(self) -> None:
    self.playwright = sync_playwright().start()
    
    self.browser = self.playwright.chromium.launch(headless=False)

  def create_new_page(self) -> None:
    self.page = self.browser.new_page()

  def open_web_page(self, url: str, option='networkidle', create_new=True) -> None:
    if create_new:
      self.create_new_page()
    self.page.goto(url, wait_until=option)

  def click_filter(self) -> None:
    self.page.get_by_role("button", name="Filter").click()

  def wait_load_state(self) -> None:
    self.page.wait_for_load_state("networkidle")

  def wait_timeout(self) -> None:
    self.page.wait_for_timeout(10000)

  def search_locator(self, html_str: str) -> Locator:
    return self.page.locator(html_str)

  def download_file(self, url: str, file_path: str) -> None:
    self.create_new_page()

    try:
      with self.page.expect_download(timeout=30000) as download_info:
        try:
          self.open_web_page(url, 'commit', False)

        except Exception as e:
          if "Download is starting" not in str(e):
            raise

      download = download_info.value
      download.save_as(file_path)

      print(f"Download saved: {file_path}")

    finally:
      self.close_page()
  
  def close_page(self):
    self.page.close()
  
  def close_browser(self):
    self.browser.close()
    self.playwright.stop()