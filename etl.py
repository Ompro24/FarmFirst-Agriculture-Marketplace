"""ETL pipeline: Extract -> Transform (Pandas) -> Load (SQLite).

Re-runnable: running it twice adds NO duplicate rows, because
  * farmers, buyers, crops, mandis, sales use INSERT OR IGNORE
    (a row whose primary key / UNIQUE value already exists is skipped)
  * weather uses UPSERT (INSERT ... ON CONFLICT DO UPDATE)
Every run writes its own log file in logs/.

Run:  python etl.py
"""
import logging
from datetime import datetime

import pandas as pd
import requests

import config
from db import Database

log = config.get_logger("etl")

# Cleaning decision: local names and spelling mistakes -> one standard name
CROP_ALIASES = {"Kanda": "Onion", "Tamatar": "Tomato", "Grape": "Grapes",
                "Anar": "Pomegranate", "Gehu": "Wheat",
                "Soyabean": "Soybean", "Soya Bean": "Soybean"}


# ---------------------------------------------------------------- EXTRACT
def extract_csv():
    return {name: pd.read_csv(config.RAW_DIR / f"{name}.csv")
            for name in ("farmers", "buyers", "sales")}


def extract_weather():
    """Daily rainfall for Nashik from Open-Meteo (no API key needed).
    If the internet is down, use the last saved copy (weather.csv)."""
    cache = config.RAW_DIR / "weather.csv"
    params = {"latitude": config.LATITUDE, "longitude": config.LONGITUDE,
              "start_date": config.START_DATE, "end_date": config.END_DATE,
              "daily": "precipitation_sum", "timezone": "Asia/Kolkata"}
    try:
        resp = requests.get(config.WEATHER_URL, params=params, timeout=30)
        resp.raise_for_status()
        daily = resp.json()["daily"]
        df = pd.DataFrame({"weather_date": daily["time"],
                           "rain_mm": daily["precipitation_sum"]})
        df.to_csv(cache, index=False)
        log.info("Weather: %d days downloaded from Open-Meteo", len(df))
    except (requests.RequestException, KeyError) as err:
        log.warning("Weather API failed (%s); using %s", err, cache)
        df = pd.read_csv(cache)
    return df


# -------------------------------------------------------------- TRANSFORM
def clean_farmers(df):
    before = len(df)
    df = df.copy()
    df["name"] = df["name"].str.strip().str.title()
    df["village"] = df["village"].str.strip().str.title()
    df["phone"] = df["phone"].astype(str).str.strip()
    df = df.drop_duplicates(subset="farmer_id")   # duplicate farmer IDs
    df = df.drop_duplicates(subset="phone")       # phone must be UNIQUE
    log.info("Farmers: %d -> %d (removed duplicates)", before, len(df))
    return df


def clean_buyers(df):
    df = df.copy()
    df["name"] = df["name"].str.strip()
    df["phone"] = df["phone"].astype(str).str.strip()
    df["buyer_type"] = df["buyer_type"].str.strip().str.title()
    return df.drop_duplicates(subset="buyer_id")


def clean_crop_names(series):
    """' ONION ' -> 'Onion', 'Kanda' -> 'Onion'."""
    return series.str.strip().str.title().replace(CROP_ALIASES)


def parse_dates(series):
    """Most dates are YYYY-MM-DD, some are DD-MM-YYYY. Try both."""
    first = pd.to_datetime(series, format="%Y-%m-%d", errors="coerce")
    second = pd.to_datetime(series, format="%d-%m-%Y", errors="coerce")
    return first.fillna(second)


def clean_sales(df, farmer_ids, buyer_ids):
    before = len(df)
    df = df.drop_duplicates(subset="sale_id").copy()
    df["crop"] = clean_crop_names(df["crop"])
    df["mandi"] = df["mandi"].str.strip().str.title().str.replace(
        "Apmc", "APMC")
    df["sale_date"] = parse_dates(df["sale_date"])
    df["due_date"] = pd.to_datetime(df["due_date"])
    df["paid_date"] = pd.to_datetime(df["paid_date"])  # blank -> NaT

    # impossible quantities are removed (we cannot guess the real value)
    df = df[df["quantity_kg"] > 0]
    # sales for farmers/buyers we do not know would break foreign keys
    df = df[df["farmer_id"].isin(farmer_ids) & df["buyer_id"].isin(buyer_ids)]
    df = df.dropna(subset=["sale_date"])
    # missing price -> median price of the same crop (median ignores outliers)
    df["price_per_kg"] = df["price_per_kg"].fillna(
        df.groupby("crop")["price_per_kg"].transform("median"))

    # engineered columns (used for analysis and the clean CSV)
    df["total_amount"] = (df["quantity_kg"] * df["price_per_kg"]).round(2)
    df["month"] = df["sale_date"].dt.strftime("%Y-%m")
    df["week"] = df["sale_date"].dt.strftime("%G-W%V")
    df["days_to_pay"] = (df["paid_date"] - df["sale_date"]).dt.days
    df["paid_on_time"] = df["paid_date"] <= df["due_date"]
    log.info("Sales: %d -> %d after cleaning", before, len(df))
    return df


# ------------------------------------------------------------------- LOAD
def load(db, farmers, buyers, sales, weather):
    """Insert everything in ONE transaction. Returns rows added per table."""
    added = {}
    with db.transaction() as cur:
        def run(table, sql, rows):
            start = db.conn.total_changes
            cur.executemany(sql, rows)
            added[table] = db.conn.total_changes - start

        run("farmers", "INSERT OR IGNORE INTO farmers VALUES (?, ?, ?, ?)",
            farmers[["farmer_id", "name", "phone", "village"]]
            .itertuples(index=False))
        run("buyers", "INSERT OR IGNORE INTO buyers VALUES (?, ?, ?, ?)",
            buyers[["buyer_id", "name", "phone", "buyer_type"]]
            .itertuples(index=False))
        run("crops", "INSERT OR IGNORE INTO crops (crop_name) VALUES (?)",
            [(c,) for c in sorted(sales["crop"].unique())])
        run("mandis", "INSERT OR IGNORE INTO mandis (mandi_name) VALUES (?)",
            [(m,) for m in sorted(sales["mandi"].unique())])
        run("weather",
            """INSERT INTO weather (weather_date, rain_mm) VALUES (?, ?)
               ON CONFLICT (weather_date) DO UPDATE
               SET rain_mm = excluded.rain_mm
               WHERE rain_mm != excluded.rain_mm""",
            weather[["weather_date", "rain_mm"]].itertuples(index=False))

        crop_ids = dict(cur.execute(
            "SELECT crop_name, crop_id FROM crops").fetchall())
        mandi_ids = dict(cur.execute(
            "SELECT mandi_name, mandi_id FROM mandis").fetchall())

        def fmt(d):
            return None if pd.isna(d) else d.strftime("%Y-%m-%d")

        rows = [(int(s.sale_id), int(s.farmer_id), int(s.buyer_id),
                 crop_ids[s.crop], mandi_ids[s.mandi], fmt(s.sale_date),
                 float(s.quantity_kg), float(s.price_per_kg),
                 fmt(s.due_date), fmt(s.paid_date))
                for s in sales.itertuples(index=False)]
        run("sales",
            "INSERT OR IGNORE INTO sales VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    return added


def run_etl(db_path=config.DB_PATH):
    # a new log file for every run, e.g. logs/etl_20261212_101500.log
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    handler = logging.FileHandler(config.LOG_DIR / f"etl_{stamp}.log")
    handler.setFormatter(logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s"))
    log.addHandler(handler)
    try:
        log.info("ETL started")
        raw = extract_csv()
        weather = extract_weather()
        weather = weather.dropna().drop_duplicates(subset="weather_date")

        farmers = clean_farmers(raw["farmers"])
        buyers = clean_buyers(raw["buyers"])
        sales = clean_sales(raw["sales"], farmers["farmer_id"],
                            buyers["buyer_id"])

        clean_dir = config.BASE_DIR / "data" / "clean"
        clean_dir.mkdir(parents=True, exist_ok=True)
        sales.to_csv(clean_dir / "sales_clean.csv", index=False)

        db = Database(db_path)
        added = load(db, farmers, buyers, sales, weather)
        db.close()
        log.info("Rows added: %s", added)
        log.info("ETL finished")
        return added
    finally:
        log.removeHandler(handler)
        handler.close()


if __name__ == "__main__":
    result = run_etl()
    print("ETL done. New rows added per table:")
    for table, count in result.items():
        print(f"  {table:<8} {count}")
