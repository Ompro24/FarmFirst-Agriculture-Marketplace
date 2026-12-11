"""Tests for ETL cleaning, re-runnable loading, export and analysis."""
import pandas as pd

import analysis
import etl
from export import export_weekly_price_lists


def make_raw():
    farmers = pd.DataFrame({
        "farmer_id": [1, 2, 2],                     # duplicate ID
        "name": [" ramesh patil", "Sita More", "Sita More"],
        "phone": ["9000000001", "9000000002", "9000000002"],
        "village": ["niphad", "Sinnar", "Sinnar"]})
    buyers = pd.DataFrame({
        "buyer_id": [1, 2], "name": ["Kisan Traders", "Fresh Mart"],
        "phone": ["8000000001", "8000000002"],
        "buyer_type": ["trader", "Retailer "]})
    sales = pd.DataFrame({
        "sale_id": [1, 2, 3, 3, 4, 5],              # sale 3 duplicated
        "farmer_id": [1, 2, 1, 1, 2, 99],           # 99 = unknown farmer
        "buyer_id": [1, 1, 2, 2, 2, 1],
        "crop": ["Onion", " KANDA ", "tomato ", "tomato ", "Onion",
                 "Onion"],
        "mandi": ["Lasalgaon APMC", " lasalgaon apmc", "Nashik APMC",
                  "Nashik APMC", "Nashik APMC", "Nashik APMC"],
        "sale_date": ["2026-09-01", "02-09-2026", "2026-09-03",
                      "2026-09-03", "2026-09-04", "2026-09-05"],
        "quantity_kg": [100, 200, 50, 50, -5, 100],  # -5 is impossible
        "price_per_kg": [20.0, None, 15.0, 15.0, 18.0, 19.0],
        "due_date": ["2026-09-08", "2026-09-09", "2026-09-10",
                     "2026-09-10", "2026-09-11", "2026-09-12"],
        "paid_date": ["2026-09-05", None, "2026-09-20", "2026-09-20",
                      None, None]})
    weather = pd.DataFrame({"weather_date": ["2026-09-01", "2026-09-02"],
                            "rain_mm": [0.0, 12.5]})
    return farmers, buyers, sales, weather


def cleaned():
    farmers, buyers, sales, weather = make_raw()
    farmers = etl.clean_farmers(farmers)
    buyers = etl.clean_buyers(buyers)
    sales = etl.clean_sales(sales, farmers["farmer_id"], buyers["buyer_id"])
    return farmers, buyers, sales, weather


def test_crop_names_are_standardised():
    raw = pd.Series([" ONION ", "Kanda", "tomato ", "Tamatar"])
    assert list(etl.clean_crop_names(raw)) == ["Onion", "Onion",
                                               "Tomato", "Tomato"]


def test_mixed_date_formats_are_parsed():
    out = etl.parse_dates(pd.Series(["2026-09-01", "02-09-2026"]))
    assert list(out.dt.strftime("%Y-%m-%d")) == ["2026-09-01",
                                                 "2026-09-02"]


def test_cleaning_rules():
    farmers, buyers, sales, _ = cleaned()
    assert len(farmers) == 2                       # duplicate removed
    assert set(buyers["buyer_type"]) == {"Trader", "Retailer"}
    assert sorted(sales["sale_id"]) == [1, 2, 3]   # dup, -5 kg, farmer 99
    assert sales["price_per_kg"].notna().all()     # missing price filled
    assert set(sales["mandi"]) == {"Lasalgaon APMC", "Nashik APMC"}


def test_etl_load_twice_creates_no_duplicates(db):
    farmers, buyers, sales, weather = cleaned()
    first = etl.load(db, farmers, buyers, sales, weather)
    second = etl.load(db, farmers, buyers, sales, weather)
    assert first["sales"] == 3
    assert all(count == 0 for count in second.values())
    assert db.query("SELECT COUNT(*) FROM sales")[0][0] == 3


def test_weekly_export_writes_csv(db, tmp_path):
    etl.load(db, *cleaned())
    files = export_weekly_price_lists(db, out_dir=tmp_path)
    assert len(files) == 1 and files[0].name == "price_list_2026-W36.csv"
    df = pd.read_csv(files[0])
    assert {"crop_name", "mandi_name", "avg_price"} <= set(df.columns)


def test_view_matches_pandas(db):
    etl.load(db, *cleaned())
    assert analysis.cross_check(db)


def test_index_changes_query_plan(db):
    before, after = analysis.index_demo(db)
    assert "SCAN" in before[0]
    assert "USING INDEX" in after[0]
