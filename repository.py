"""CRUD classes. Every query uses ? placeholders (parameterised queries),
so user input can never change the SQL (protects against SQL injection)."""
from datetime import date, timedelta

from config import get_logger

log = get_logger(__name__)


class FarmerRepository:
    def __init__(self, db):
        self.db = db

    def add(self, name, phone, village):
        with self.db.transaction() as cur:
            cur.execute(
                "INSERT INTO farmers (name, phone, village) VALUES (?, ?, ?)",
                (name.strip().title(), phone.strip(), village.strip().title()),
            )
            log.info("Added farmer %s", cur.lastrowid)
            return cur.lastrowid

    def get(self, farmer_id):
        rows = self.db.query(
            "SELECT * FROM farmers WHERE farmer_id = ?", (farmer_id,)
        )
        return rows[0] if rows else None

    def update(self, farmer_id, phone, village):
        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE farmers SET phone = ?, village = ? "
                "WHERE farmer_id = ?",
                (phone.strip(), village.strip().title(), farmer_id),
            )
            return cur.rowcount  # 0 means farmer not found

    def delete(self, farmer_id):
        # Fails with IntegrityError if the farmer has sales (foreign key)
        with self.db.transaction() as cur:
            cur.execute("DELETE FROM farmers WHERE farmer_id = ?",
                        (farmer_id,))
            return cur.rowcount


class BuyerRepository:
    def __init__(self, db):
        self.db = db

    def add(self, name, phone, buyer_type):
        with self.db.transaction() as cur:
            cur.execute(
                "INSERT INTO buyers (name, phone, buyer_type) "
                "VALUES (?, ?, ?)",
                (name.strip(), phone.strip(), buyer_type.strip().title()),
            )
            return cur.lastrowid

    def get(self, buyer_id):
        rows = self.db.query(
            "SELECT * FROM buyers WHERE buyer_id = ?", (buyer_id,)
        )
        return rows[0] if rows else None


class SaleRepository:
    def __init__(self, db):
        self.db = db

    # Fixed SQL text; only the name typed by the user is a ? parameter
    LOOKUPS = {
        "crop": "SELECT crop_id FROM crops WHERE lower(crop_name) = lower(?)",
        "mandi": "SELECT mandi_id FROM mandis "
                 "WHERE lower(mandi_name) = lower(?)",
    }

    def _lookup_id(self, kind, name):
        rows = self.db.query(self.LOOKUPS[kind], (name.strip(),))
        if not rows:
            raise ValueError(f"Unknown {kind}: {name}")
        return rows[0][0]

    def add(self, farmer_id, buyer_id, crop_name, mandi_name,
            quantity_kg, price_per_kg, sale_date=None, credit_days=7):
        sale_date = sale_date or date.today()
        due_date = sale_date + timedelta(days=credit_days)
        crop_id = self._lookup_id("crop", crop_name)
        mandi_id = self._lookup_id("mandi", mandi_name)
        with self.db.transaction() as cur:
            cur.execute(
                """INSERT INTO sales (farmer_id, buyer_id, crop_id, mandi_id,
                       sale_date, quantity_kg, price_per_kg, due_date)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (farmer_id, buyer_id, crop_id, mandi_id, sale_date.isoformat(),
                 quantity_kg, price_per_kg, due_date.isoformat()),
            )
            log.info("Added sale %s", cur.lastrowid)
            return cur.lastrowid

    def record_payment(self, sale_id, paid_date=None):
        paid_date = paid_date or date.today()
        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE sales SET paid_date = ? WHERE sale_id = ?",
                (paid_date.isoformat(), sale_id),
            )
            return cur.rowcount

    def delete(self, sale_id):
        with self.db.transaction() as cur:
            cur.execute("DELETE FROM sales WHERE sale_id = ?", (sale_id,))
            return cur.rowcount
