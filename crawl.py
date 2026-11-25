import sys

import aiohttp
from urllib.parse import urljoin, urlsplit
from bs4 import BeautifulSoup, Tag

import asyncio

def normalize_url(url):
    """
    Normalize a URL to obtain only the desired components: path and query string.
    """
    # Split the URL into its components
    split_url = urlsplit(url)
    result = split_url.netloc+split_url.path
    cleaned_url = result.rstrip('/').lower()
    
    return cleaned_url

def get_heading_from_html(html: str) -> str:
    """
    Extract the first heading (h1) from the given HTML string using b eautifulsoup4.
    """
    soup = BeautifulSoup(html, 'html.parser')
    h1_tag = soup.find('h1')
    
    if h1_tag and isinstance(h1_tag, Tag):
        return h1_tag.get_text(strip=True)
    else:
        h2_tag = soup.find('h2')
        if h2_tag and isinstance(h2_tag, Tag):
            return h2_tag.get_text(strip=True)
    
    return ""

def get_first_paragraph_from_html(html: str) -> str:
    """
    Extract the first paragraph from the given HTML string.
    """
    soup = BeautifulSoup(html, 'html.parser')
    
    # Try to find the first <p> tag within a <main> tag
    main_tag = soup.find('main')
    if main_tag:
        p_tag = main_tag.find('p')
        if p_tag and isinstance(p_tag, Tag):
            return p_tag.get_text(strip=True)
    
    # If no <main> tag or no <p> tag within <main>, find the first <p> tag in the entire document
    p_tag = soup.find('p')
    if p_tag and isinstance(p_tag, Tag):
        return p_tag.get_text(strip=True)
    
    return ""

def get_urls_from_html(html: str, base_url: str) -> list:
    """
    Extract all URLs from the given HTML string and return them as a list.
    """
    soup = BeautifulSoup(html, 'html.parser')
    urls = []
    
    for a_tag in soup.find_all('a', href=True):
        href = a_tag['href']
        urls.append(urljoin(base_url, href))
    return urls

def get_images_from_html(html: str, base_url: str) -> list:
    """
    Extract all image URLs from the given HTML string and return them as a list.
    """
    soup = BeautifulSoup(html, 'html.parser')
    images = []
    
    for img_tag in soup.find_all('img', src=True):
        src = img_tag['src']
        images.append(urljoin(base_url, src))
    return images

def extract_page_data(html: str, page_url: str) -> dict:
    """
    html is an HTML string
    page_url is the absolute URL of the page (used for converting relative URLs)
    It returns a dictionary with keys: url, heading, first_paragraph, outgoing_links, image_urls
    """
    url = page_url
    heading = get_heading_from_html(html)
    first_paragraph = get_first_paragraph_from_html(html)
    outgoing_links = get_urls_from_html(html, page_url)
    image_urls = get_images_from_html(html, page_url)

    return {
        "url": url,
        "heading": heading,
        "first_paragraph": first_paragraph,
        "outgoing_links": outgoing_links,
        "image_urls": image_urls,
    }

class AsyncCrawler:
    def __init__(self, base_url):
        self.base_url = base_url
        self.base_domain = urlsplit(base_url).netloc
        self.page_data = {}
        self.visited = set()
        self.lock = asyncio.Lock()
        self.max_concurrency = int(sys.argv[2])
        self.semaphore = asyncio.Semaphore(self.max_concurrency)
        self.session = None
        self.max_pages = int(sys.argv[3])
        self.should_stop = False
        self.all_tasks = set()

    async def __aenter__(self):
        self.session = aiohttp.ClientSession(headers={"User-Agent": "BootCrawler/1.0"})
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.session.close()

    async def add_page_visit(self, normalized_url):
        async with self.lock:
            if self.should_stop:
                return False
            elif normalized_url in self.visited:
                return False
            elif len(self.visited) >= self.max_pages:
                print(f"Reached maximum number of pages to crawl.")
                self.should_stop = True
                return False
            self.visited.add(normalized_url)
            return True

    async def crawl(self):
        await self.crawl_page(self.base_url)
        return self.page_data
    
    async def get_html(self, url: str) -> str:
        """
        Takes URL string and returns HTML string or raises exception
        """
        try:
            async with self.session.get(url, headers={"User-Agent": "BootCrawler/1.0"}) as response:
                if response.status == 200:
                    content_type = response.headers.get("content-type", "")
                    if "text/html" not in content_type:
                        raise Exception(f"got non-HTML response: {content_type}")
                    return await response.text()
                if response.status > 399:
                    raise Exception(f"got HTTP error: {response.status} {response.reason}")
                else:
                    raise Exception(f"got HTTP error: {response.status} {response.reason}")
        except Exception as e:
            raise Exception(f"network error while fetching {url}: {e}")
        return None  
    
    async def crawl_page(self, current_url: str) -> None:
        if self.should_stop:
            return

        current_url_obj = urlsplit(current_url)
        if current_url_obj.netloc != self.base_domain:
            return

        normalized_url = normalize_url(current_url)

        is_new = await self.add_page_visit(normalized_url)
        if not is_new:
            return

        async with self.semaphore:
            print(
                f"Crawling {current_url} (Active: {self.max_concurrency - self.semaphore._value})"
            )
            html = await self.get_html(current_url)
            if html is None:
                return

            page_info = extract_page_data(html, current_url)
            async with self.lock:
                self.page_data[normalized_url] = page_info

            next_urls = page_info["outgoing_links"]

        if self.should_stop:
            return

        tasks: list[asyncio.Task[None]] = []
        for next_url in next_urls:
            task = asyncio.create_task(self.crawl_page(next_url))
            tasks.append(task)
            self.all_tasks.add(task)

        if tasks:
            try:
                await asyncio.gather(*tasks, return_exceptions=True)
            finally:
                for task in tasks:
                    self.all_tasks.discard(task)

async def crawl_site_async(base_url: str) -> dict:
    """
    Crawl the site asynchronously and return the page data.
    """
    async with AsyncCrawler(base_url) as crawler:
        page_data = await crawler.crawl()
    return page_data
    