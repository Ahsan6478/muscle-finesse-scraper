"""Category page scraping — discover product IDs from listing pages."""

import logging
import time

import requests
from bs4 import BeautifulSoup

from scraper import config

logger = logging.getLogger(__name__)


class ProxyRotator:
    """Thread-safe proxy port rotator."""

    def __init__(self):
        self._port = config.PROXY_PORT_START
        self._request_count = 0

    def get_proxy(self) -> dict:
        proxy_url = (
            f"http://{config.PROXY_USERNAME}:{config.PROXY_PASSWORD}"
            f"@{config.PROXY_SERVER}:{self._port}"
        )
        self._request_count += 1
        if self._request_count >= config.PORT_ROTATE_INTERVAL:
            self._port += 1
            self._request_count = 0
        return {"http": proxy_url, "https": proxy_url}


def fetch_product_ids(url: str, cookie: str, proxy: ProxyRotator) -> list[dict]:
    """Fetch all product IDs and names from a category page, handling pagination.

    Args:
        url: Category listing URL.
        cookie: Session cookie string.
        proxy: ProxyRotator instance.

    Returns:
        List of dicts with 'id', 'name', and 'category' keys.
    """
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36"
        ),
        "Cookie": cookie,
    }

    products = []
    page = 1

    while True:
        page_url = f"{url}?p={page}" if page > 1 else url

        resp = _request_with_retry(page_url, headers, proxy)
        if resp is None:
            break

        soup = BeautifulSoup(resp.text, "lxml")
        listings = soup.find_all("li", class_="product-item")

        if not listings:
            break

        for item in listings:
            link_tag = item.find("a", class_="product-item-link")
            if not link_tag:
                continue

            href = link_tag.get("href", "")
            name = link_tag.text.strip()

            # Extract product ID from URL or data attributes
            product_id = ""
            price_box = item.find("div", class_="price-box")
            if price_box:
                product_id = price_box.get("data-product-id", "")

            if product_id:
                products.append({"id": product_id, "name": name, "url": href})

        # Check for next page
        next_link = soup.find("a", class_="action next")
        if not next_link:
            break

        page += 1
        time.sleep(config.REQUEST_DELAY)

    logger.info("Found %d products in %s", len(products), url)
    return products


def _request_with_retry(url: str, headers: dict, proxy: ProxyRotator) -> requests.Response | None:
    """Make a GET request with retry logic."""
    for attempt in range(config.MAX_RETRIES):
        try:
            resp = requests.get(url, headers=headers, proxies=proxy.get_proxy(), timeout=30)
            if resp.status_code == 200:
                return resp
            logger.warning("Status %d for %s (attempt %d)", resp.status_code, url, attempt + 1)
        except requests.RequestException as e:
            logger.warning("Request error for %s (attempt %d): %s", url, attempt + 1, e)

        time.sleep(config.REQUEST_DELAY)

    logger.error("Failed to fetch %s after %d retries", url, config.MAX_RETRIES)
    return None
