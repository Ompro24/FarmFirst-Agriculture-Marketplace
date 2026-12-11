"""Settings and logging for FarmFirst.

Settings are read from the .env file (never committed to Git).
All file paths use pathlib so they work on macOS, Windows and Linux.
"""
import logging
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DB_PATH = BASE_DIR / os.getenv("DB_PATH", "farmfirst.db")
SCHEMA_PATH = BASE_DIR / "schema.sql"
RAW_DIR = BASE_DIR / "data" / "raw"
EXPORT_DIR = BASE_DIR / "data" / "exports"
LOG_DIR = BASE_DIR / "logs"

# Open-Meteo weather settings (Nashik)
WEATHER_URL = os.getenv(
    "WEATHER_URL", "https://archive-api.open-meteo.com/v1/archive"
)
LATITUDE = float(os.getenv("LATITUDE", "19.9975"))
LONGITUDE = float(os.getenv("LONGITUDE", "73.7898"))
START_DATE = os.getenv("START_DATE", "2026-09-01")
END_DATE = os.getenv("END_DATE", "2026-11-30")

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")


def get_logger(name, log_file="farmfirst.log"):
    """Return a logger that writes to logs/<log_file>."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.setLevel(LOG_LEVEL)
        fmt = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
        )
        file_handler = logging.FileHandler(LOG_DIR / log_file)
        file_handler.setFormatter(fmt)
        logger.addHandler(file_handler)
    return logger
