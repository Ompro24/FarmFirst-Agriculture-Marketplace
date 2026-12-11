"""FarmFirst menu-driven command-line app.

Run:  python app.py
"""
import sqlite3
from datetime import date

import analysis
from config import get_logger
from db import Database
from export import export_weekly_price_lists
from repository import BuyerRepository, FarmerRepository, SaleRepository

log = get_logger(__name__)

MENU = """
========== FarmFirst - Nashik ==========
 1. Add farmer
 2. View farmer
 3. Update farmer (phone / village)
 4. Delete farmer
 5. Add buyer
 6. Record a sale
 7. Record payment for a sale
 8. Delete a sale
 9. Buyer reliability report (business question)
10. Export weekly price lists (CSV)
11. Rainfall vs price
 0. Exit
========================================"""


def ask_int(prompt):
    while True:
        try:
            return int(input(prompt))
        except ValueError:
            print("Please enter a whole number.")


def ask_float(prompt):
    while True:
        try:
            return float(input(prompt))
        except ValueError:
            print("Please enter a number.")


def ask_date(prompt):
    text = input(prompt + " (YYYY-MM-DD, blank = today): ").strip()
    return date.fromisoformat(text) if text else date.today()


class FarmFirstApp:
    def __init__(self, db):
        self.db = db
        self.farmers = FarmerRepository(db)
        self.buyers = BuyerRepository(db)
        self.sales = SaleRepository(db)
        self.actions = {
            "1": self.add_farmer, "2": self.view_farmer,
            "3": self.update_farmer, "4": self.delete_farmer,
            "5": self.add_buyer, "6": self.add_sale,
            "7": self.record_payment, "8": self.delete_sale,
            "9": self.reliability_report, "10": self.export_prices,
            "11": self.rain_report,
        }

    def run(self):
        while True:
            print(MENU)
            choice = input("Choose an option: ").strip()
            if choice == "0":
                print("Goodbye!")
                break
            action = self.actions.get(choice)
            if not action:
                print("Invalid choice.")
                continue
            try:
                action()
            except sqlite3.IntegrityError as err:
                # UNIQUE / CHECK / FOREIGN KEY rule broken -> rolled back
                print(f"Not saved - database rule broken: {err}")
            except ValueError as err:
                print(f"Invalid input: {err}")
            except sqlite3.Error as err:
                log.exception("Database error")
                print(f"Database error: {err}")

    # ---------- farmers
    def add_farmer(self):
        new_id = self.farmers.add(input("Name: "), input("Phone: "),
                                  input("Village: "))
        print(f"Farmer added with ID {new_id}")

    def view_farmer(self):
        row = self.farmers.get(ask_int("Farmer ID: "))
        print(dict(row) if row else "Farmer not found.")

    def update_farmer(self):
        changed = self.farmers.update(ask_int("Farmer ID: "),
                                      input("New phone: "),
                                      input("New village: "))
        print("Updated." if changed else "Farmer not found.")

    def delete_farmer(self):
        fid = ask_int("Farmer ID: ")
        if input(f"Really delete farmer {fid}? (y/n): ").lower() != "y":
            return
        deleted = self.farmers.delete(fid)
        print("Deleted." if deleted else "Farmer not found.")

    # ---------- buyers and sales
    def add_buyer(self):
        new_id = self.buyers.add(input("Business name: "),
                                 input("Phone: "),
                                 input("Type (Trader/Retailer/Exporter): "))
        print(f"Buyer added with ID {new_id}")

    def add_sale(self):
        new_id = self.sales.add(
            farmer_id=ask_int("Farmer ID: "),
            buyer_id=ask_int("Buyer ID: "),
            crop_name=input("Crop (e.g. Onion): "),
            mandi_name=input("Mandi (e.g. Lasalgaon APMC): "),
            quantity_kg=ask_float("Quantity (kg): "),
            price_per_kg=ask_float("Price per kg (Rs): "),
            sale_date=ask_date("Sale date"),
        )
        print(f"Sale recorded with ID {new_id} (payment due in 7 days)")

    def record_payment(self):
        changed = self.sales.record_payment(ask_int("Sale ID: "),
                                            ask_date("Paid on"))
        print("Payment recorded." if changed else "Sale not found.")

    def delete_sale(self):
        deleted = self.sales.delete(ask_int("Sale ID: "))
        print("Deleted." if deleted else "Sale not found.")

    # ---------- reports
    def reliability_report(self):
        view = analysis.reliability_from_view(self.db)
        cols = ["buyer_id", "name", "purchases", "active_months",
                "on_time_pct", "unpaid", "regularity", "reliability"]
        regular = view[view["regularity"] == "Regular"]
        print("\nRegular buyers, most reliable first:")
        print(regular.sort_values("on_time_pct", ascending=False)[cols]
              .head(15).to_string(index=False))
        print("\nAll buyers by regularity x reliability:")
        print(analysis.summary(view))
        print("\nPandas cross-check matches SQL view:",
              analysis.cross_check(self.db))

    def export_prices(self):
        week = input("Week like 2026-W40 (blank = all weeks): ").strip()
        files = export_weekly_price_lists(self.db, week=week or None)
        print(f"{len(files)} file(s) written:")
        for f in files:
            print("  ", f.name)

    def rain_report(self):
        print(analysis.sql_df(self.db, analysis.RAIN_SQL)
              .to_string(index=False))
        print("Correlation rain vs price:",
              analysis.rain_price_correlation(self.db))


if __name__ == "__main__":
    database = Database()
    try:
        FarmFirstApp(database).run()
    finally:
        database.close()
