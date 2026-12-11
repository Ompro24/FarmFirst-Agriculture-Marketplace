# FarmFirst – Crop Sales and Price Analytics (Nashik, Variant D)

A Python + SQLite backend for an agri-marketplace in Nashik. It stores farmers,
crops, mandis, buyers and sales; cleans and loads data with a re-runnable ETL
pipeline; pulls daily rainfall from the Open-Meteo API; and answers the
business question:

> **Which buyers purchase regularly, and how reliable are their payments?**

Special requirement: **export weekly price lists as CSV files**.

All data is synthetic (generated with Faker).

## How to run on macOS

Open **Terminal** (zsh) in the project folder:

```bash
python3 -m venv venv            # 1. create a virtual environment
source venv/bin/activate        # 2. switch it on
pip install -r requirements.txt # 3. install packages
cp .env.example .env            # 4. create your settings file
python seed.py                  # 5. generate messy synthetic CSV data
python etl.py                   # 6. clean + load into farmfirst.db
python etl.py                   # 7. run again: 0 new rows (no duplicates)
python analysis.py              # 8. SQL + Pandas analysis
python app.py                   # 9. menu-driven app (CRUD + CSV export)
python -m pytest -v             # 10. run tests
flake8 .                        # 11. check PEP8 style
```

## Files

| File | What it does |
|---|---|
| `schema.sql` | 6 tables (3NF) with PK, FK, UNIQUE and CHECK, plus the view `v_buyer_reliability` |
| `config.py` | Reads `.env`, builds `pathlib` paths, sets up logging |
| `db.py` | `Database` class: connect, `PRAGMA foreign_keys = ON`, transaction with commit/rollback |
| `repository.py` | CRUD classes `FarmerRepository`, `BuyerRepository`, `SaleRepository` (parameterised queries) |
| `seed.py` | Makes 2,500 farmers, 150 buyers, 15,000 sales (5,000/month × 3) with deliberate errors |
| `etl.py` | Extract (CSV + Open-Meteo API) → Transform (Pandas) → Load (INSERT OR IGNORE / UPSERT) |
| `export.py` | Weekly price list CSVs → `data/exports/price_list_YYYY-Www.csv` |
| `analysis.py` | JOIN, CTE, RANK(), running total, view, Pandas cross-check, rainfall, EXPLAIN |
| `app.py` | Menu-driven command-line app |
| `tests/` | pytest tests using an in-memory SQLite fixture |
| `reports/` | Saved pytest results, flake8 reports, analysis output, final PDF report |

## ER diagram

```mermaid
erDiagram
    FARMERS ||--o{ SALES : "sells"
    BUYERS  ||--o{ SALES : "buys"
    CROPS   ||--o{ SALES : "crop sold"
    MANDIS  ||--o{ SALES : "sold at"
    WEATHER ||--o{ SALES : "same date (analysis join)"

    FARMERS { int farmer_id PK
              text name
              text phone UK
              text village }
    BUYERS  { int buyer_id PK
              text name
              text phone UK
              text buyer_type "CHECK Trader/Retailer/Exporter" }
    CROPS   { int crop_id PK
              text crop_name UK }
    MANDIS  { int mandi_id PK
              text mandi_name UK }
    SALES   { int sale_id PK
              int farmer_id FK
              int buyer_id FK
              int crop_id FK
              int mandi_id FK
              text sale_date
              real quantity_kg "CHECK > 0"
              real price_per_kg "CHECK > 0"
              text due_date
              text paid_date "NULL = unpaid" }
    WEATHER { text weather_date PK
              real rain_mm "CHECK >= 0" }
```

## Cleaning decisions

| Problem in raw data | Decision | Why |
|---|---|---|
| 60 duplicate farmer IDs | Keep first, drop rest | One farmer = one row (primary key) |
| Names with spaces / lower case | `strip()` + `title()` | Consistent display and matching |
| Crop names `" ONION "`, `Kanda`, `Tamatar`… | Strip, title-case, map local names | One crop = one row in `crops` |
| Mandi names `" lasalgaon apmc"` | Strip, title-case, fix "APMC" | Matches the UNIQUE mandi name |
| ~3% missing prices | Fill with **median** price of that crop | Median isn't pulled by extreme values; row keeps its quantity |
| ~1% quantity = −100 | Drop row | A real quantity can't be guessed |
| ~5% dates as DD-MM-YYYY | Parse both formats | No sale lost |
| ~1% duplicated sales | Drop by `sale_id` | Would double-count revenue |
| 20 sales for unknown farmer 99999 | Drop row | Would break the foreign key |
| `buyer_type` as `trader`, `retailer ` | Strip + title-case | Must pass the CHECK constraint |

Result: 15,150 raw sales → **14,830 clean sales** loaded. Running `etl.py` a second time adds **0** rows.

## Security

- Settings are in `.env`, which is listed in `.gitignore` and never committed. `.env.example` shows the keys.
- Open-Meteo needs no API key.
- All SQL uses `?` placeholders (parameterised queries).

## AI disclosure

This project was built with help from an AI assistant (Claude by Anthropic). Code was generated with the assistant, then run, tested and reviewed by the student.
