"""Special requirement: export weekly price lists as CSV files.

One file per week, e.g. data/exports/price_list_2026-W40.csv, with the
min / average / max price of every crop at every mandi that week.
"""
import pandas as pd

from config import EXPORT_DIR, get_logger

log = get_logger(__name__)

PRICE_SQL = """
SELECT s.sale_date, c.crop_name, m.mandi_name, s.price_per_kg, s.quantity_kg
FROM sales AS s
JOIN crops  AS c ON c.crop_id  = s.crop_id
JOIN mandis AS m ON m.mandi_id = s.mandi_id
"""


def weekly_price_table(db):
    df = pd.read_sql_query(PRICE_SQL, db.conn, parse_dates=["sale_date"])
    df["week"] = df["sale_date"].dt.strftime("%G-W%V")  # ISO week
    table = (df.groupby(["week", "crop_name", "mandi_name"])
               .agg(min_price=("price_per_kg", "min"),
                    avg_price=("price_per_kg", "mean"),
                    max_price=("price_per_kg", "max"),
                    total_kg=("quantity_kg", "sum"),
                    num_sales=("price_per_kg", "count"))
               .round(2)
               .reset_index())
    return table


def export_weekly_price_lists(db, out_dir=EXPORT_DIR, week=None):
    """Write one CSV per week (or only the given week). Returns file paths."""
    out_dir.mkdir(parents=True, exist_ok=True)
    table = weekly_price_table(db)
    if week:
        table = table[table["week"] == week]
    files = []
    for wk, part in table.groupby("week"):
        path = out_dir / f"price_list_{wk}.csv"
        part.drop(columns="week").to_csv(path, index=False)
        files.append(path)
    log.info("Exported %d weekly price lists to %s", len(files), out_dir)
    return files
