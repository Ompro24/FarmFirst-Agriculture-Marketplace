"""Build reports/FarmFirst_Report.pdf (2-3 pages).

Edit STUDENT / ROLL_NO below, then run:  python reports/make_report.py
"""
from pathlib import Path

from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (Paragraph, SimpleDocTemplate, Table,
                                TableStyle)

STUDENT = "Your Name"
ROLL_NO = "Your Roll No."
OUT = Path(__file__).resolve().parent / "FarmFirst_Report.pdf"

styles = getSampleStyleSheet()
H1, H2, BODY = styles["Title"], styles["Heading2"], styles["BodyText"]
BODY.fontSize, BODY.leading = 9.5, 12.5
SMALL = styles["BodyText"].clone("small", fontSize=8, leading=10)


def para(text):
    return Paragraph(text, BODY)


def table(rows, widths):
    data = [[Paragraph(str(c), SMALL) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DCE8D5")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return t


def er_diagram():
    d = Drawing(17 * cm, 6.2 * cm)
    boxes = {
        "FARMERS": (0, 120, "farmer_id PK | name | phone UQ | village"),
        "BUYERS": (0, 40, "buyer_id PK | name | phone UQ | type CHECK"),
        "SALES": (165, 70, "sale_id PK | farmer_id FK | buyer_id FK | "
                           "crop_id FK | mandi_id FK"),
        "CROPS": (360, 135, "crop_id PK | crop_name UQ"),
        "MANDIS": (360, 80, "mandi_id PK | mandi_name UQ"),
        "WEATHER": (360, 15, "weather_date PK | rain_mm CHECK"),
    }
    w, h = 120, 40
    for name, (x, y, cols) in boxes.items():
        width = 160 if name == "SALES" else w
        d.add(Rect(x, y, width, h, fillColor=colors.HexColor("#F1F6EE"),
                   strokeColor=colors.HexColor("#4A7A3A")))
        d.add(String(x + 4, y + h - 12, name, fontSize=8,
                     fontName="Helvetica-Bold"))
        words = cols.split(" | ")
        half = (len(words) + 1) // 2
        d.add(String(x + 4, y + 16, ", ".join(words[:half]), fontSize=6))
        d.add(String(x + 4, y + 6, ", ".join(words[half:]), fontSize=6))
    links = [((120, 140), (165, 100), "1 : N"), ((120, 60), (165, 80),
                                                 "1 : N"),
             ((360, 155), (325, 105), "1 : N"), ((360, 100), (325, 95),
                                                 "1 : N"),
             ((360, 35), (325, 75), "date join")]
    for (x1, y1), (x2, y2), label in links:
        d.add(Line(x1, y1, x2, y2, strokeColor=colors.HexColor("#4A7A3A")))
        d.add(String((x1 + x2) / 2 - 8, (y1 + y2) / 2 + 3, label,
                     fontSize=6))
    return d


def build():
    s = []
    s.append(Paragraph("FarmFirst - Crop Sales and Price Analytics "
                       "(Nashik, Variant D)", H1))
    s.append(para(f"<b>Student:</b> {STUDENT} &nbsp; <b>Roll no:</b> "
                  f"{ROLL_NO} &nbsp; <b>Case Study:</b> 54, ITM Skills "
                  "University"))

    s.append(Paragraph("1. Problem and approach", H2))
    s.append(para(
        "Farmers in Nashik record prices on paper and sell via middlemen. I "
        "built a Python 3 + SQLite backend that stores farmers, crops, "
        "mandis, buyers and sales; cleans synthetic data with a re-runnable "
        "Pandas ETL pipeline; pulls daily rainfall from the Open-Meteo API; "
        "offers a menu-driven CRUD app; and exports weekly price lists as "
        "CSV. Business question: <i>which buyers purchase regularly, and how "
        "reliable are their payments?</i>"))

    s.append(Paragraph("2. Database design (3NF)", H2))
    s.append(er_diagram())
    s.append(table([
        ["Table", "Justification"],
        ["farmers", "One row per farmer; phone UNIQUE stops duplicates."],
        ["crops", "Master list so 'Onion', 'onion ', 'Kanda' are one crop; "
                  "the name is stored once (3NF)."],
        ["mandis", "Market yards stored once; sales refer by mandi_id."],
        ["buyers", "buyer_type limited by CHECK to Trader/Retailer/Exporter."],
        ["sales", "Fact table: only foreign keys + facts of the sale. "
                  "CHECK quantity > 0, price > 0, due_date >= sale_date. "
                  "paid_date NULL = unpaid. total_amount is not stored "
                  "because it is derived (quantity x price)."],
        ["weather", "One row per date (PK) from Open-Meteo; joined to sales "
                    "by date for analysis."],
    ], [2.5 * cm, 14.5 * cm]))
    s.append(para(
        "Each non-key column depends only on its table's key (no partial or "
        "transitive dependencies), so the schema is in 3NF. "
        "<font face='Courier'>PRAGMA foreign_keys = ON</font> is run on "
        "every connection."))

    s.append(Paragraph("3. ETL pipeline and cleaning decisions", H2))
    s.append(para(
        "seed.py generates 2,500 farmers, 150 buyers and 15,000 sales "
        "(5,000 per month, Sep-Nov 2026) with deliberate errors. etl.py "
        "extracts the CSVs and the weather API (falling back to the saved "
        "CSV if offline), cleans with Pandas, and loads in one transaction "
        "using INSERT OR IGNORE (and UPSERT for weather). A second run adds "
        "0 rows. Each run writes its own log file."))
    s.append(table([
        ["Problem", "Decision", "Rows"],
        ["Duplicate farmer IDs", "Keep first", "60"],
        ["Crop names: case, spaces, local names", "strip, title, alias map",
         "all"],
        ["Missing price", "Median price of that crop", "445"],
        ["Quantity <= 0", "Drop (true value unknown)", "150"],
        ["Duplicate sales", "Drop by sale_id", "150"],
        ["Unknown farmer ID", "Drop (would break FK)", "20"],
        ["DD-MM-YYYY dates", "Parse both formats", "750"],
    ], [6.5 * cm, 7.5 * cm, 3 * cm]))
    s.append(para("Result: 15,150 raw sales -> 14,830 clean sales. New "
                  "columns: total_amount, month, ISO week, days_to_pay, "
                  "paid_on_time."))

    s.append(Paragraph("4. Application", H2))
    s.append(para(
        "app.py is a menu-driven CLI built from classes: Database (connect, "
        "transaction with commit/rollback), FarmerRepository, "
        "BuyerRepository, SaleRepository (parameterised CRUD) and "
        "FarmFirstApp (menu). IntegrityError, ValueError and sqlite3.Error "
        "are caught so the app never crashes; e.g. deleting a farmer who has "
        "sales is blocked by the foreign key and rolled back. Option 10 "
        "writes one CSV per ISO week with min/avg/max price per crop and "
        "mandi (14 files)."))

    s.append(Paragraph("5. SQL analysis and results", H2))
    s.append(para(
        "analysis.py contains a JOIN + GROUP BY (value per crop and mandi), "
        "a CTE with RANK() OVER (PARTITION BY buyer_type) for the top 3 "
        "buyers per type, a running total with SUM() OVER (ORDER BY month), "
        "and the view <b>v_buyer_reliability</b>. Regular = active in all 3 "
        "months; Reliable = at least 80% of sales paid by the due date "
        "(sale + 7 days), Average = 50-80%, Risky &lt; 50%."))
    s.append(table([
        ["150 buyers", "Reliable", "Average", "Risky"],
        ["Regular (55)", "26", "17", "12"],
        ["Occasional (95)", "38", "30", "27"],
    ], [4.25 * cm] * 4))
    s.append(para(
        "26 buyers are regular and reliable (best partners); 12 regular "
        "buyers pay late and should be asked for advance payment. The same "
        "table computed in Pandas (merge + groupby) matches the view "
        "(cross-check = True)."))
    s.append(para(
        "<b>Rainfall:</b> average prices on rainy days (>= 2.5 mm) and dry "
        "days differ by under 2%, and the correlation of daily rain with "
        "daily average price is -0.07, i.e. no effect. This is expected "
        "because synthetic prices are random."))
    s.append(para(
        "<b>Index:</b> for <font face='Courier'>WHERE buyer_id = 7 AND "
        "sale_date &gt;= '2026-10-01'</font> the plan was "
        "<font face='Courier'>SCAN sales</font> before and "
        "<font face='Courier'>SEARCH sales USING INDEX idx_sales_buyer_date"
        "</font> after creating the index on (buyer_id, sale_date)."))

    s.append(Paragraph("6. Code quality", H2))
    s.append(para(
        "17 pytest tests (fixtures with an in-memory SQLite database) cover "
        "constraints, CRUD, rollback, cleaning rules, ETL re-runs, CSV "
        "export, the view/Pandas cross-check and the index. flake8 found 2 "
        "long lines, which were fixed (0 issues). Logging goes to logs/. "
        "Settings are in .env (git-ignored); .env.example is committed. "
        "Work is tracked in Git with step-by-step commits."))

    s.append(Paragraph("7. Limitations", H2))
    s.append(para(
        "Synthetic data, so the rainfall finding says nothing about real "
        "markets; one payment per sale (no part payments); one weather point "
        "for the whole district; correlation is not causation; command-line "
        "only with no user login."))

    s.append(Paragraph("8. AI tool disclosure", H2))
    s.append(para(
        "I used Claude (Anthropic), an AI assistant, to help write the code "
        "and documentation. I ran, tested and reviewed every part and can "
        "explain and modify it."))

    SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=2 * cm,
                      rightMargin=2 * cm, topMargin=1.6 * cm,
                      bottomMargin=1.6 * cm).build(s)
    print("Report written to", OUT)


if __name__ == "__main__":
    build()
