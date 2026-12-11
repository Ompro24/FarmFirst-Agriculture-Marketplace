"""SQL + Pandas analysis.

  1. JOIN + aggregate : sales value per crop per mandi
  2. CTE + RANK()     : top 3 buyers in each buyer type
  3. Window SUM()     : running total of sales value by month
  4. VIEW             : v_buyer_reliability (business question)
  5. Pandas           : same business answer, cross-checked with the view
  6. Weather          : does rainfall change crop prices?
  7. Index            : EXPLAIN QUERY PLAN before and after an index

Run:  python analysis.py
"""
import pandas as pd

from db import Database

JOIN_SQL = """
SELECT c.crop_name, m.mandi_name,
       COUNT(*)                                  AS num_sales,
       ROUND(SUM(s.quantity_kg * s.price_per_kg)) AS total_value
FROM sales AS s
JOIN crops  AS c ON c.crop_id  = s.crop_id
JOIN mandis AS m ON m.mandi_id = s.mandi_id
GROUP BY c.crop_name, m.mandi_name
ORDER BY total_value DESC
LIMIT 10
"""

CTE_RANK_SQL = """
WITH buyer_totals AS (
    SELECT b.buyer_type, b.name,
           SUM(s.quantity_kg * s.price_per_kg) AS total_value
    FROM sales AS s
    JOIN buyers AS b ON b.buyer_id = s.buyer_id
    GROUP BY b.buyer_id
),
ranked AS (
    SELECT buyer_type, name, ROUND(total_value) AS total_value,
           RANK() OVER (PARTITION BY buyer_type
                        ORDER BY total_value DESC) AS rank_in_type
    FROM buyer_totals
)
SELECT * FROM ranked WHERE rank_in_type <= 3
"""

RUNNING_TOTAL_SQL = """
SELECT strftime('%Y-%m', sale_date)            AS month,
       ROUND(SUM(quantity_kg * price_per_kg))  AS month_value,
       ROUND(SUM(SUM(quantity_kg * price_per_kg))
             OVER (ORDER BY strftime('%Y-%m', sale_date))) AS running_total
FROM sales
GROUP BY month
"""

RAIN_SQL = """
SELECT c.crop_name,
       CASE WHEN w.rain_mm >= 2.5 THEN 'Rainy day' ELSE 'Dry day' END
           AS day_type,
       ROUND(AVG(s.price_per_kg), 2) AS avg_price,
       COUNT(*) AS num_sales
FROM sales AS s
JOIN crops   AS c ON c.crop_id = s.crop_id
JOIN weather AS w ON w.weather_date = s.sale_date
GROUP BY c.crop_name, day_type
ORDER BY c.crop_name, day_type
"""

INDEX_TEST_SQL = ("SELECT * FROM sales "
                  "WHERE buyer_id = 7 AND sale_date >= '2026-10-01'")


def sql_df(db, sql):
    return pd.read_sql_query(sql, db.conn)


def reliability_from_view(db):
    return sql_df(db, "SELECT * FROM v_buyer_reliability ORDER BY buyer_id")


def reliability_from_pandas(db):
    """Answer the same business question using only Pandas."""
    sales = sql_df(db, "SELECT * FROM sales")
    buyers = sql_df(db, "SELECT * FROM buyers")
    df = sales.merge(buyers, on="buyer_id")                     # merge
    for col in ("sale_date", "due_date", "paid_date"):
        df[col] = pd.to_datetime(df[col])                       # dates
    df["value"] = df["quantity_kg"] * df["price_per_kg"]
    df["month"] = df["sale_date"].dt.strftime("%Y-%m")
    df["on_time"] = df["paid_date"] <= df["due_date"]
    df["late"] = df["paid_date"] > df["due_date"]
    df["unpaid"] = df["paid_date"].isna()

    out = (df.groupby(["buyer_id", "name", "buyer_type"])       # groupby
             .agg(purchases=("sale_id", "count"),
                  active_months=("month", "nunique"),
                  total_value=("value", "sum"),
                  paid_on_time=("on_time", "sum"),
                  paid_late=("late", "sum"),
                  unpaid=("unpaid", "sum"))
             .reset_index())
    out["total_value"] = out["total_value"].round(2)
    pct = 100 * out["paid_on_time"] / out["purchases"]
    out["on_time_pct"] = pct.round(1)
    out["regularity"] = out["active_months"].map(
        lambda m: "Regular" if m >= 3 else "Occasional")
    out["reliability"] = pct.map(
        lambda p: "Reliable" if p >= 80 else
        ("Average" if p >= 50 else "Risky"))
    return out.sort_values("buyer_id").reset_index(drop=True)


def cross_check(db):
    """True if the SQL view and the Pandas code give the same answer."""
    view = reliability_from_view(db)
    pandas_result = reliability_from_pandas(db)[view.columns]
    try:
        # atol=0.1: SQLite ROUND and Pandas round can differ in the last
        # decimal for halves (56.25 -> 56.3 vs 56.2), so allow 0.1
        pd.testing.assert_frame_equal(view, pandas_result,
                                      check_dtype=False, atol=0.1)
        return True
    except AssertionError:
        return False


def rain_price_correlation(db):
    df = sql_df(db, """SELECT w.rain_mm, AVG(s.price_per_kg) AS avg_price
                       FROM sales s JOIN weather w
                         ON w.weather_date = s.sale_date
                       GROUP BY s.sale_date""")
    return round(df["rain_mm"].corr(df["avg_price"]), 3)


def explain(db, sql):
    return [row[3] for row in db.query("EXPLAIN QUERY PLAN " + sql)]


def index_demo(db):
    """Return the query plan before and after creating the index."""
    with db.transaction() as cur:
        cur.execute("DROP INDEX IF EXISTS idx_sales_buyer_date")
    before = explain(db, INDEX_TEST_SQL)
    with db.transaction() as cur:
        cur.execute("CREATE INDEX idx_sales_buyer_date "
                    "ON sales (buyer_id, sale_date)")
    after = explain(db, INDEX_TEST_SQL)
    return before, after


def summary(view):
    return (view.groupby(["regularity", "reliability"])
                .size().unstack(fill_value=0))


def main():
    pd.set_option("display.width", 120)
    db = Database()

    print("\n1) JOIN: top crop + mandi combinations by value")
    print(sql_df(db, JOIN_SQL).to_string(index=False))

    print("\n2) CTE + RANK(): top 3 buyers per buyer type")
    print(sql_df(db, CTE_RANK_SQL).to_string(index=False))

    print("\n3) Window SUM(): monthly running total")
    print(sql_df(db, RUNNING_TOTAL_SQL).to_string(index=False))

    view = reliability_from_view(db)
    print("\n4) VIEW v_buyer_reliability: regular buyers, most reliable "
          "first")
    regular = view[view["regularity"] == "Regular"]
    print(regular.sort_values("on_time_pct", ascending=False)
          .head(10).to_string(index=False))
    print("\nBuyers by regularity x reliability:")
    print(summary(view))

    print("\n5) Pandas cross-check matches SQL view:", cross_check(db))

    print("\n6) Rainfall vs price (rainy day = rain >= 2.5 mm)")
    print(sql_df(db, RAIN_SQL).to_string(index=False))
    print("Correlation (daily rain vs daily avg price):",
          rain_price_correlation(db))

    before, after = index_demo(db)
    print("\n7) EXPLAIN QUERY PLAN for:", INDEX_TEST_SQL)
    print("   BEFORE index:", before)
    print("   AFTER  index:", after)
    db.close()


if __name__ == "__main__":
    main()
