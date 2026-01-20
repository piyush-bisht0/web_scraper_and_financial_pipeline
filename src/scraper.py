"""Multi-threaded web scraper with BeautifulSoup and Selenium fallback."""
import requests
import random
import time
import re
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor, as_completed
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from typing import List, Dict, Optional, Set
from pathlib import Path
from datetime import datetime
from urllib.parse import urljoin, urlparse


def load_user_agents() -> List[str]:
    """Load user agents from config file."""
    ua_file = Path(__file__).parent.parent / "config" / "user_agents.txt"
    if ua_file.exists():
        return [line.strip() for line in ua_file.read_text().splitlines() if line.strip()]
    return ["Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"]


USER_AGENTS = load_user_agents()


class ScraperSession:
    """Persistent session with retry logic."""
    def __init__(self, max_retries: int = 3):
        self.session = requests.Session()
        self.max_retries = max_retries
        self.session.headers.update({
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        })
    
    def get(self, url: str, timeout: int = 10, proxy: Optional[str] = None) -> Optional[requests.Response]:
        """Get URL with exponential backoff retry."""
        for attempt in range(self.max_retries):
            try:
                self.session.headers['User-Agent'] = random.choice(USER_AGENTS)
                proxies = {'http': proxy, 'https': proxy} if proxy else None
                response = self.session.get(url, timeout=timeout, proxies=proxies)
                response.raise_for_status()
                return response
            except requests.exceptions.RequestException as e:
                wait_time = (2 ** attempt) + random.uniform(0, 1)
                if attempt < self.max_retries - 1:
                    print(f"[retry {attempt+1}/{self.max_retries}] {url}: {e}, waiting {wait_time:.1f}s")
                    time.sleep(wait_time)
                else:
                    print(f"[requests] Failed {url} after {self.max_retries} attempts: {e}")
        return None


def scrape_with_requests(url: str, timeout: int = 10, session: Optional[ScraperSession] = None) -> Optional[str]:
    """Scrape URL using requests + BeautifulSoup."""
    if session is None:
        session = ScraperSession()
    
    response = session.get(url, timeout=timeout)
    return response.text if response else None


def scrape_with_selenium(url: str, timeout: int = 15, scroll: bool = True) -> Optional[str]:
    """Scrape URL using Selenium for dynamic content."""
    driver = None
    try:
        options = Options()
        options.add_argument("--headless")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument(f"user-agent={random.choice(USER_AGENTS)}")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)
        driver.set_page_load_timeout(timeout)
        
        # Stealth techniques
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        
        driver.get(url)
        
        # Wait for body to load
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        # Scroll to load lazy content
        if scroll:
            scroll_page(driver)
        
        time.sleep(2)  # Final wait for AJAX
        html = driver.page_source
        return html
    except Exception as e:
        print(f"[selenium] Failed {url}: {e}")
        return None
    finally:
        if driver:
            driver.quit()


def scroll_page(driver, pause: float = 0.5, max_scrolls: int = 5):
    """Scroll page to trigger lazy loading."""
    last_height = driver.execute_script("return document.body.scrollHeight")
    scrolls = 0
    
    while scrolls < max_scrolls:
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(pause)
        
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            break
        
        last_height = new_height
        scrolls += 1


def parse_html(html: str, url: str) -> List[Dict[str, str]]:
    """Parse HTML and extract article data with enhanced selectors."""
    soup = BeautifulSoup(html, "lxml")
    articles = []
    seen_urls: Set[str] = set()
    
    # Multiple selector strategies
    selectors = [
        # Strategy 1: article tags
        {"tags": ["article"], "limit": 50},
        # Strategy 2: common news classes
        {"tags": ["div", "section"], "class_pattern": ["article", "news", "story", "post", "item"], "limit": 50},
        # Strategy 3: list items in news sections
        {"tags": ["li"], "class_pattern": ["story", "headline", "item"], "limit": 30},
    ]
    
    for strategy in selectors:
        elements = []
        if "class_pattern" in strategy:
            elements = soup.find_all(
                strategy["tags"],
                class_=lambda c: c and any(x in str(c).lower() for x in strategy["class_pattern"])
            )
        else:
            for tag in strategy["tags"]:
                elements.extend(soup.find_all(tag, limit=strategy.get("limit", 50)))
        
        for element in elements[:strategy.get("limit", 50)]:
            article_data = extract_article_data(element, url)
            if article_data and article_data["url"] and article_data["url"] not in seen_urls:
                seen_urls.add(article_data["url"])
                articles.append(article_data)
    
    return articles[:100]  # Cap at 100 articles per page


def extract_article_data(element, base_url: str) -> Optional[Dict[str, str]]:
    """Extract structured data from an article element."""
    # Find title
    title_tag = element.find(["h1", "h2", "h3", "h4", "h5"])
    if not title_tag:
        # Try finding by class
        title_tag = element.find(class_=lambda c: c and any(
            x in str(c).lower() for x in ["title", "headline"]
        ))
    
    if not title_tag:
        return None
    
    title = title_tag.get_text(strip=True)
    if len(title) < 10:  # Skip very short titles
        return None
    
    # Find link
    link_tag = title_tag.find("a") or element.find("a")
    link = ""
    if link_tag and link_tag.get("href"):
        link = urljoin(base_url, link_tag["href"])
    
    # Extract date if available
    date_str = ""
    date_tag = element.find(["time", "span"], class_=lambda c: c and any(
        x in str(c).lower() for x in ["date", "time", "publish"]
    ))
    if date_tag:
        date_str = date_tag.get("datetime") or date_tag.get_text(strip=True)
    
    # Extract author if available
    author = ""
    author_tag = element.find(class_=lambda c: c and any(
        x in str(c).lower() for x in ["author", "byline"]
    ))
    if author_tag:
        author = author_tag.get_text(strip=True)
    
    # Extract snippet/description
    snippet = ""
    desc_tag = element.find(["p", "div"], class_=lambda c: c and any(
        x in str(c).lower() for x in ["description", "summary", "excerpt", "snippet"]
    ))
    if desc_tag:
        snippet = desc_tag.get_text(strip=True)[:300]
    else:
        snippet = element.get_text(strip=True)[:300]
    
    # Extract category/tag if available
    category = ""
    cat_tag = element.find(class_=lambda c: c and any(
        x in str(c).lower() for x in ["category", "tag", "section"]
    ))
    if cat_tag:
        category = cat_tag.get_text(strip=True)
    
    return {
        "title": title,
        "url": link,
        "source_url": base_url,
        "snippet": snippet,
        "published_date": date_str,
        "author": author,
        "category": category
    }


def detect_pagination(soup: BeautifulSoup, base_url: str) -> List[str]:
    """Detect pagination links."""
    paginated_urls = []
    
    # Common pagination patterns
    pagination_selectors = [
        {"name": "a", "class": ["next", "pagination", "page"]},
        {"name": "a", "rel": ["next"]},
    ]
    
    for selector in pagination_selectors:
        links = soup.find_all(**selector)
        for link in links[:5]:  # Limit pagination depth
            href = link.get("href")
            if href:
                full_url = urljoin(base_url, href)
                if full_url not in paginated_urls and urlparse(full_url).netloc == urlparse(base_url).netloc:
                    paginated_urls.append(full_url)
    
    # Look for page number patterns in links
    all_links = soup.find_all("a", href=True)
    for link in all_links:
        href = link["href"]
        if re.search(r'[?&]page=\d+|/page/\d+|[?&]p=\d+', href):
            full_url = urljoin(base_url, href)
            if full_url not in paginated_urls and urlparse(full_url).netloc == urlparse(base_url).netloc:
                paginated_urls.append(full_url)
                if len(paginated_urls) >= 3:  # Limit to 3 extra pages
                    break
    
    return paginated_urls[:3]


def scrape_url(url: str, use_selenium: bool = False, follow_pagination: bool = False, 
               session: Optional[ScraperSession] = None) -> List[Dict[str, str]]:
    """Scrape a single URL and return parsed articles."""
    print(f"Scraping: {url}")
    
    if session is None:
        session = ScraperSession()
    
    html = scrape_with_selenium(url) if use_selenium else scrape_with_requests(url, session=session)
    
    if not html and not use_selenium:
        print(f"Retrying {url} with Selenium...")
        html = scrape_with_selenium(url)
    
    all_articles = []
    
    if html:
        articles = parse_html(html, url)
        print(f"Found {len(articles)} articles from {url}")
        all_articles.extend(articles)
        
        # Handle pagination if enabled
        if follow_pagination and not use_selenium:
            soup = BeautifulSoup(html, "lxml")
            paginated_urls = detect_pagination(soup, url)
            
            if paginated_urls:
                print(f"Found {len(paginated_urls)} pagination links")
                for page_url in paginated_urls:
                    print(f"  -> Scraping page: {page_url}")
                    page_html = scrape_with_requests(page_url, session=session)
                    if page_html:
                        page_articles = parse_html(page_html, page_url)
                        all_articles.extend(page_articles)
                        time.sleep(random.uniform(1, 2))  # Rate limiting
    
    return all_articles


def scrape_urls(urls: List[str], max_workers: int = 5, use_selenium: bool = False, 
                follow_pagination: bool = False) -> List[Dict[str, str]]:
    """Scrape multiple URLs concurrently with shared session."""
    all_articles = []
    session = ScraperSession(max_retries=3)
    completed = 0
    total = len(urls)
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(scrape_url, url, use_selenium, follow_pagination, session): url 
            for url in urls
        }
        
        for future in as_completed(futures):
            completed += 1
            try:
                articles = future.result()
                all_articles.extend(articles)
                print(f"Progress: {completed}/{total} URLs completed, {len(all_articles)} total articles")
            except Exception as e:
                print(f"Error processing {futures[future]}: {e}")
    
    return all_articles


def extract_urls_from_sitemap(sitemap_url: str) -> List[str]:
    """Extract URLs from XML sitemap."""
    try:
        session = ScraperSession()
        response = session.get(sitemap_url)
        if not response:
            return []
        
        soup = BeautifulSoup(response.text, "xml")
        urls = [loc.text for loc in soup.find_all("loc")]
        print(f"Found {len(urls)} URLs in sitemap")
        return urls
    except Exception as e:
        print(f"Failed to parse sitemap {sitemap_url}: {e}")
        return []
