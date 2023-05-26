# Muscle Finesse Scraper

Product catalog scraper for [musclefinessewholesale.com](https://musclefinessewholesale.com) — extracts supplements, clothing, accessories, and food items with automated pricing markup and Shopify-compatible CSV export.

## Features

- **Authenticated scraping** — Playwright-based browser login for session cookies.
- **Proxy rotation** — SmartProxy integration with port cycling.
- **Shopify-format export** — CSV/JSON output ready for Shopify import.
- **Price markup** — configurable markup multiplier (default 1.5x).
- **Inventory management** — auto-zeros stock below configurable threshold.
- **Variant support** — expands multi-variant products into separate rows.
- **Image downloading** — saves product images locally.
- **Price updater** — refresh prices/inventory without full re-scrape.

## Setup

```bash
pip install -r requirements.txt
playwright install firefox
cp .env.example .env
# Fill in credentials in .env
```

## Usage

```bash
# Full scrape of all categories
python main.py

# Update prices and inventory only
python main.py --update

# Merge multiple output files
python main.py --concat
```

## Project Structure

```
muscle-finesse-scraper/
├── main.py                 # CLI entry point (scrape/update/concat)
├── scraper/
│   ├── config.py           # Environment config and validation
│   ├── auth.py             # Playwright browser login for cookies
│   ├── catalog.py          # Category page scraping with proxy rotation
│   └── product.py          # Product detail extraction and Shopify formatting
├── links_muscle.json       # 90+ category URLs
├── output/                 # Generated data (gitignored)
├── .env.example
├── requirements.txt
└── .gitignore
```

## Configuration

| Variable | Description | Default |
|---|---|---|
| `MF_EMAIL` | Login email | required |
| `MF_PASSWORD` | Login password | required |
| `PROXY_USERNAME` | SmartProxy username | required |
| `PROXY_PASSWORD` | SmartProxy password | required |
| `PRICE_MARKUP` | Price multiplier | 1.5 |
| `MIN_STOCK_THRESHOLD` | Zero stock below this | 2 |
| `REQUEST_DELAY` | Seconds between requests | 0.5 |
