-- FarmFirst (Nashik) database schema, normalised to 3NF.
-- Every table stores ONE kind of thing; sales only keep IDs (foreign keys).

PRAGMA foreign_keys = ON;

-- 1. Farmers who sell crops
CREATE TABLE IF NOT EXISTS farmers (
    farmer_id INTEGER PRIMARY KEY,
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL UNIQUE,
    village   TEXT NOT NULL
);

-- 2. Crop master list (stops "Onion", "onion " and "Kanda" being 3 crops)
CREATE TABLE IF NOT EXISTS crops (
    crop_id   INTEGER PRIMARY KEY,
    crop_name TEXT NOT NULL UNIQUE
);

-- 3. Mandis (market yards) around Nashik
CREATE TABLE IF NOT EXISTS mandis (
    mandi_id   INTEGER PRIMARY KEY,
    mandi_name TEXT NOT NULL UNIQUE
);

-- 4. Buyers (traders, retailers, exporters)
CREATE TABLE IF NOT EXISTS buyers (
    buyer_id   INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    phone      TEXT NOT NULL UNIQUE,
    buyer_type TEXT NOT NULL
        CHECK (buyer_type IN ('Trader', 'Retailer', 'Exporter'))
);

-- 5. Sales: the main table. One row = one farmer selling one crop
--    to one buyer at one mandi on one day.
--    paid_date is NULL while the buyer has not paid yet.
CREATE TABLE IF NOT EXISTS sales (
    sale_id      INTEGER PRIMARY KEY,
    farmer_id    INTEGER NOT NULL REFERENCES farmers (farmer_id),
    buyer_id     INTEGER NOT NULL REFERENCES buyers (buyer_id),
    crop_id      INTEGER NOT NULL REFERENCES crops (crop_id),
    mandi_id     INTEGER NOT NULL REFERENCES mandis (mandi_id),
    sale_date    TEXT NOT NULL,
    quantity_kg  REAL NOT NULL CHECK (quantity_kg > 0),
    price_per_kg REAL NOT NULL CHECK (price_per_kg > 0),
    due_date     TEXT NOT NULL,
    paid_date    TEXT,
    CHECK (due_date >= sale_date),
    CHECK (paid_date IS NULL OR paid_date >= sale_date)
);

-- 6. Daily rainfall for Nashik from the Open-Meteo API
CREATE TABLE IF NOT EXISTS weather (
    weather_date TEXT PRIMARY KEY,
    rain_mm      REAL NOT NULL CHECK (rain_mm >= 0)
);

-- VIEW for the business question:
-- "Which buyers purchase regularly, and how reliable are their payments?"
--   regular  = bought in at least 3 different months
--   reliable = paid on or before the due date in at least 80% of sales
-- DROP + CREATE so any change you make here is used on the next run
DROP VIEW IF EXISTS v_buyer_reliability;
CREATE VIEW v_buyer_reliability AS
SELECT
    b.buyer_id,
    b.name,
    b.buyer_type,
    COUNT(s.sale_id)                                   AS purchases,
    COUNT(DISTINCT strftime('%Y-%m', s.sale_date))     AS active_months,
    ROUND(SUM(s.quantity_kg * s.price_per_kg), 2)      AS total_value,
    SUM(CASE WHEN s.paid_date <= s.due_date
             THEN 1 ELSE 0 END)                        AS paid_on_time,
    SUM(CASE WHEN s.paid_date > s.due_date
             THEN 1 ELSE 0 END)                        AS paid_late,
    SUM(CASE WHEN s.paid_date IS NULL
             THEN 1 ELSE 0 END)                        AS unpaid,
    ROUND(100.0 * SUM(CASE WHEN s.paid_date <= s.due_date
                           THEN 1 ELSE 0 END)
          / COUNT(s.sale_id), 1)                       AS on_time_pct,
    CASE WHEN COUNT(DISTINCT strftime('%Y-%m', s.sale_date)) >= 3
         THEN 'Regular' ELSE 'Occasional' END          AS regularity,
    CASE
        WHEN 100.0 * SUM(CASE WHEN s.paid_date <= s.due_date
                              THEN 1 ELSE 0 END) / COUNT(s.sale_id) >= 80
            THEN 'Reliable'
        WHEN 100.0 * SUM(CASE WHEN s.paid_date <= s.due_date
                              THEN 1 ELSE 0 END) / COUNT(s.sale_id) >= 50
            THEN 'Average'
        ELSE 'Risky'
    END                                                AS reliability
FROM buyers AS b
JOIN sales AS s ON s.buyer_id = b.buyer_id
GROUP BY b.buyer_id, b.name, b.buyer_type;
