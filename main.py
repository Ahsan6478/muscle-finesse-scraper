"""Muscle Finesse wholesale product scraper.

Scrapes product catalog from musclefinessewholesale.com, applies price markup,
and exports in Shopify-compatible CSV/JSON format.

Usage:
    python main.py                  # Full scrape of all categories
    python main.py --update         # Update prices/inventory only
    python main.py --concat         # Merge multiple output files
"""

import argparse
import json
import logging
from pathlib import Path

import pandas as pd

from scraper import config
from scraper.auth import get_session_cookies
from scraper.catalog import ProxyRotator, fetch_product_ids
from scraper.product import scrape_product, update_product_prices

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("muscle-finesse")


def save_output(records: list[dict], filename: str = "muscle_finesse"):
    """Save records to CSV and JSON."""
    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.DataFrame(records)
    df.to_csv(config.OUTPUT_DIR / f"{filename}.csv", index=False)
    df.to_json(config.OUTPUT_DIR / f"{filename}.json", orient="records", indent=2)
    logger.info("Saved %d rows to %s", len(records), config.OUTPUT_DIR / filename)


def full_scrape():
    """Run a full product scrape across all categories."""
    if not config.LINKS_FILE.exists():
        logger.error("Links file not found: %s", config.LINKS_FILE)
        return

    with open(config.LINKS_FILE, "r") as f:
        categories = json.load(f)

    logger.info("Authenticating...")
    cookie = get_session_cookies()
    proxy = ProxyRotator()

    all_rows = []

    for category, url in categories.items():
        logger.info("=== Category: %s ===", category)

        products = fetch_product_ids(url, cookie, proxy)

        for product in products:
            rows = scrape_product(product, category, cookie, proxy)
            all_rows.extend(rows)

        # Incremental save after each category
        save_output(all_rows)

    logger.info("Scraping complete. Total rows: %d", len(all_rows))


def update_prices():
    """Update prices and inventory for existing products."""
    csv_path = config.OUTPUT_DIR / "muscle_finesse.csv"
    if not csv_path.exists():
        logger.error("No existing data found at %s", csv_path)
        return

    if not config.LINKS_FILE.exists():
        logger.error("Links file not found: %s", config.LINKS_FILE)
        return

    df = pd.read_csv(csv_path)
    logger.info("Loaded %d existing rows", len(df))

    with open(config.LINKS_FILE, "r") as f:
        categories = json.load(f)

    logger.info("Authenticating...")
    cookie = get_session_cookies()
    proxy = ProxyRotator()

    for category, url in categories.items():
        logger.info("Updating prices for: %s", category)

        products = fetch_product_ids(url, cookie, proxy)

        for product in products:
            updates = update_product_prices(product["url"], cookie, proxy)

            for update in updates:
                barcode = update.get("barcode", "")
                if not barcode:
                    continue

                mask = df["Variant Barcode"] == barcode
                if mask.any():
                    df.loc[mask, "Variant Price"] = update["price"]
                    df.loc[mask, "Variant Inventory Qty"] = update["quantity"]

    df.to_csv(csv_path, index=False)
    logger.info("Prices updated and saved to %s", csv_path)


def concat_outputs():
    """Concatenate multiple output CSV files into one."""
    if not config.OUTPUT_DIR.exists():
        logger.error("Output directory not found")
        return

    dfs = []
    for csv_file in config.OUTPUT_DIR.glob("muscle_finesse*.csv"):
        try:
            dfs.append(pd.read_csv(csv_file))
        except Exception as e:
            logger.warning("Failed to read %s: %s", csv_file, e)

    if not dfs:
        logger.warning("No output files found.")
        return

    combined = pd.concat(dfs, ignore_index=True).drop_duplicates()
    out_path = config.OUTPUT_DIR / "muscle_finesse_combined.csv"
    combined.to_csv(out_path, index=False)
    logger.info("Combined %d rows into %s", len(combined), out_path)


def main():
    parser = argparse.ArgumentParser(description="Scrape Muscle Finesse wholesale products")
    parser.add_argument("--update", action="store_true", help="Update prices/inventory only")
    parser.add_argument("--concat", action="store_true", help="Merge multiple output files")
    args = parser.parse_args()

    if args.concat:
        concat_outputs()
    elif args.update:
        update_prices()
    else:
        full_scrape()


if __name__ == "__main__":
    main()
