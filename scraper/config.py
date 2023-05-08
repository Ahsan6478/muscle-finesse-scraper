"""Configuration loaded from environment variables."""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# --- Muscle Finesse account ---
MF_EMAIL = os.getenv("MF_EMAIL", "")
MF_PASSWORD = os.getenv("MF_PASSWORD", "")

# --- Proxy ---
PROXY_USERNAME = os.getenv("PROXY_USERNAME", "")
PROXY_PASSWORD = os.getenv("PROXY_PASSWORD", "")
PROXY_SERVER = os.getenv("PROXY_SERVER", "us.smartproxy.com")
PROXY_PORT_START = int(os.getenv("PROXY_PORT_START", "10000"))

# --- Pricing ---
PRICE_MARKUP = float(os.getenv("PRICE_MARKUP", "1.5"))
MIN_STOCK_THRESHOLD = int(os.getenv("MIN_STOCK_THRESHOLD", "2"))

# --- Scraper ---
REQUEST_DELAY = float(os.getenv("REQUEST_DELAY", "0.5"))
PORT_ROTATE_INTERVAL = int(os.getenv("PORT_ROTATE_INTERVAL", "20"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "15"))

# --- Paths ---
BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"
IMAGES_DIR = OUTPUT_DIR / "images"
LINKS_FILE = BASE_DIR / "links_muscle.json"

BASE_URL = "https://musclefinessewholesale.com"

# --- Validation ---
_missing = []
if not MF_EMAIL:
    _missing.append("MF_EMAIL")
if not MF_PASSWORD:
    _missing.append("MF_PASSWORD")
if not PROXY_USERNAME:
    _missing.append("PROXY_USERNAME")
if not PROXY_PASSWORD:
    _missing.append("PROXY_PASSWORD")

if _missing:
    print(f"ERROR: Missing required env vars: {', '.join(_missing)}")
    print("Copy .env.example to .env and fill in your credentials.")
    sys.exit(1)
