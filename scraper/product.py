"""Product detail extraction — scrape individual product pages for Shopify-format data."""

import logging
import os
import time

import requests
from bs4 import BeautifulSoup

from scraper import config
from scraper.catalog import ProxyRotator

logger = logging.getLogger(__name__)


def scrape_product(
    product: dict,
    category: str,
    cookie: str,
    proxy: ProxyRotator,
) -> list[dict]:
    """Scrape a single product page and return Shopify-formatted row(s).

    Each variant becomes a separate row. The first row includes the product-level
    fields (title, description, images); subsequent rows only include variant fields.

    Args:
        product: Dict with 'id', 'name', 'url' keys.
        category: Category name for this product.
        cookie: Session cookie string.
        proxy: ProxyRotator instance.

    Returns:
        List of Shopify-format dicts (one per variant).
    """
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36"
        ),
        "Cookie": cookie,
    }

    url = product["url"]
    resp = _fetch_with_retry(url, headers, proxy)
    if resp is None:
        return []

    soup = BeautifulSoup(resp.text, "lxml")
    rows = []

    # Basic product info
    title = _text(soup.find("span", class_="base"))
    sku = _text(soup.find("div", {"itemprop": "sku"}))
    description_html = ""
    desc_div = soup.find("div", {"itemprop": "description"})
    if desc_div:
        description_html = str(desc_div)

    # Handle for Shopify (URL slug)
    handle = url.split("/")[-1].replace(".html", "")

    # Images
    images = _extract_images(soup)
    image_str = ";".join(images) if images else ""

    # Detect clothing category for option naming
    is_clothing = any(kw in category.lower() for kw in ["clothing", "shirt", "short", "hoodie", "vest", "jogger"])

    # Variants
    variants = _extract_variants(soup)

    if not variants:
        # Single product (no variants)
        price = _extract_single_price(soup)
        qty = _extract_single_quantity(soup)

        rows.append(_build_row(
            handle=handle,
            title=title,
            description_html=description_html,
            category=category,
            sku=sku,
            image_src=images[0] if images else "",
            all_images=image_str,
            variant_option_name="Title",
            variant_option_value="Default Title",
            price=price,
            quantity=qty,
            barcode="",
            is_first=True,
        ))
    else:
        for i, variant in enumerate(variants):
            option_name = "Size" if is_clothing else "Material"
            if variant.get("flavor"):
                option_name = "Flavor"

            rows.append(_build_row(
                handle=handle,
                title=title if i == 0 else "",
                description_html=description_html if i == 0 else "",
                category=category if i == 0 else "",
                sku=variant.get("sku", sku),
                image_src=images[0] if images and i == 0 else "",
                all_images=image_str if i == 0 else "",
                variant_option_name=option_name,
                variant_option_value=variant.get("label", ""),
                price=variant.get("price", ""),
                quantity=variant.get("quantity", ""),
                barcode=variant.get("barcode", ""),
                is_first=(i == 0),
            ))

    # Download images
    _download_images(images, handle)

    return rows


def update_product_prices(
    url: str,
    cookie: str,
    proxy: ProxyRotator,
) -> list[dict]:
    """Scrape only price and inventory data for updating existing records.

    Returns:
        List of dicts with 'barcode', 'price', 'quantity' keys.
    """
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36"
        ),
        "Cookie": cookie,
    }

    resp = _fetch_with_retry(url, headers, proxy)
    if resp is None:
        return []

    soup = BeautifulSoup(resp.text, "lxml")
    variants = _extract_variants(soup)

    if not variants:
        price = _extract_single_price(soup)
        qty = _extract_single_quantity(soup)
        return [{"barcode": "", "price": price, "quantity": qty}]

    return [
        {
            "barcode": v.get("barcode", ""),
            "price": v.get("price", ""),
            "quantity": v.get("quantity", ""),
        }
        for v in variants
    ]


# -- Extraction helpers -------------------------------------------------------

def _extract_variants(soup: BeautifulSoup) -> list[dict]:
    """Extract variant rows from the product options table."""
    variants = []
    table = soup.find("table", class_="grouped")
    if not table:
        return variants

    for row in table.find_all("tr"):
        cells = row.find_all("td")
        if len(cells) < 2:
            continue

        variant = {}

        # Label (flavor/size/material)
        label_tag = cells[0].find("strong") or cells[0]
        variant["label"] = label_tag.text.strip()

        # Price
        price_span = row.find("span", class_="price")
        if price_span:
            raw_price = price_span.text.strip().replace("£", "").replace(",", "")
            try:
                variant["price"] = str(round(float(raw_price) * config.PRICE_MARKUP, 2))
            except ValueError:
                variant["price"] = ""

        # Quantity
        qty_input = row.find("input", class_="qty")
        if qty_input:
            max_val = qty_input.get("max", "0")
            try:
                qty = int(max_val)
                variant["quantity"] = "0" if qty <= config.MIN_STOCK_THRESHOLD else str(qty)
            except ValueError:
                variant["quantity"] = "0"

        # Barcode (from data attribute or hidden field)
        barcode_el = row.find("td", class_="col barcode") or row.find("span", class_="barcode")
        if barcode_el:
            variant["barcode"] = barcode_el.text.strip()
        else:
            variant["barcode"] = ""

        # SKU
        sku_el = row.find("td", class_="col sku") or row.find("span", class_="sku")
        if sku_el:
            variant["sku"] = sku_el.text.strip()

        variants.append(variant)

    return variants


def _extract_single_price(soup: BeautifulSoup) -> str:
    """Extract price from a non-variant product page."""
    price_span = soup.find("span", class_="price")
    if not price_span:
        return ""
    raw = price_span.text.strip().replace("£", "").replace(",", "")
    try:
        return str(round(float(raw) * config.PRICE_MARKUP, 2))
    except ValueError:
        return ""


def _extract_single_quantity(soup: BeautifulSoup) -> str:
    """Extract stock quantity from a non-variant product page."""
    qty_input = soup.find("input", id="qty")
    if not qty_input:
        return "0"
    try:
        qty = int(qty_input.get("max", "0"))
        return "0" if qty <= config.MIN_STOCK_THRESHOLD else str(qty)
    except ValueError:
        return "0"


def _extract_images(soup: BeautifulSoup) -> list[str]:
    """Extract product image URLs."""
    images = []
    gallery = soup.find_all("img", class_="gallery-placeholder__image")
    if not gallery:
        gallery = soup.find_all("img", {"itemprop": "image"})

    for img in gallery:
        src = img.get("src", "")
        if src and "placeholder" not in src:
            images.append(src)

    return images


def _download_images(urls: list[str], handle: str):
    """Download product images to the images directory."""
    config.IMAGES_DIR.mkdir(parents=True, exist_ok=True)

    for i, url in enumerate(urls):
        ext = url.split(".")[-1].split("?")[0]
        filename = f"{handle}_{i}.{ext}" if i > 0 else f"{handle}.{ext}"
        filepath = config.IMAGES_DIR / filename

        if filepath.exists():
            continue

        try:
            resp = requests.get(url, timeout=30)
            resp.raise_for_status()
            filepath.write_bytes(resp.content)
        except requests.RequestException as e:
            logger.warning("Failed to download image %s: %s", url, e)


def _build_row(
    handle: str,
    title: str,
    description_html: str,
    category: str,
    sku: str,
    image_src: str,
    all_images: str,
    variant_option_name: str,
    variant_option_value: str,
    price: str,
    quantity: str,
    barcode: str,
    is_first: bool,
) -> dict:
    """Build a Shopify-compatible CSV row."""
    return {
        "Handle": handle,
        "Title": title if is_first else "",
        "Body (HTML)": description_html if is_first else "",
        "Product Category": category if is_first else "",
        "Type": category if is_first else "",
        "Published": "TRUE" if is_first else "",
        "Option1 Name": variant_option_name,
        "Option1 Value": variant_option_value,
        "Variant SKU": sku,
        "Variant Price": price,
        "Variant Inventory Qty": quantity,
        "Variant Barcode": barcode,
        "Image Src": image_src,
        "Image Position": "1" if image_src else "",
        "Variant Inventory Policy": "deny",
        "Variant Fulfillment Service": "manual",
        "Variant Requires Shipping": "TRUE",
        "Variant Taxable": "TRUE",
        "Variant Weight Unit": "kg",
    }


def _fetch_with_retry(url: str, headers: dict, proxy: ProxyRotator) -> requests.Response | None:
    """GET request with retries."""
    for attempt in range(config.MAX_RETRIES):
        try:
            resp = requests.get(url, headers=headers, proxies=proxy.get_proxy(), timeout=30)
            if resp.status_code == 200:
                return resp
        except requests.RequestException as e:
            logger.warning("Request error for %s (attempt %d): %s", url, attempt + 1, e)

        time.sleep(config.REQUEST_DELAY)

    logger.error("Failed to fetch %s after %d retries", url, config.MAX_RETRIES)
    return None


def _text(tag) -> str:
    """Safely extract text from a BS4 tag."""
    return tag.text.strip() if tag else ""
