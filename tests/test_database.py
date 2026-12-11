"""Tests for the schema rules and the CRUD classes."""
import sqlite3
from datetime import date

import pytest

from repository import BuyerRepository, FarmerRepository, SaleRepository


def test_foreign_keys_are_on(db):
    assert db.query("PRAGMA foreign_keys")[0][0] == 1


def test_add_and_get_farmer(db):
    repo = FarmerRepository(db)
    fid = repo.add("  suresh pawar ", "9111111111", "sinnar")
    farmer = repo.get(fid)
    assert farmer["name"] == "Suresh Pawar"
    assert farmer["village"] == "Sinnar"


def test_update_farmer(sample_db):
    repo = FarmerRepository(sample_db)
    assert repo.update(1, "9222222222", "Yeola") == 1
    assert repo.get(1)["village"] == "Yeola"


def test_duplicate_phone_is_rejected(sample_db):
    with pytest.raises(sqlite3.IntegrityError):
        FarmerRepository(sample_db).add("Other", "9000000001", "Niphad")


def test_invalid_buyer_type_is_rejected(db):
    with pytest.raises(sqlite3.IntegrityError):
        BuyerRepository(db).add("X", "8111111111", "Farmer")


def test_negative_quantity_is_rejected(sample_db):
    with pytest.raises(sqlite3.IntegrityError):
        SaleRepository(sample_db).add(1, 1, "Onion", "Lasalgaon APMC",
                                      -10, 20)


def test_sale_for_unknown_farmer_is_rejected(sample_db):
    with pytest.raises(sqlite3.IntegrityError):
        SaleRepository(sample_db).add(999, 1, "Onion", "Lasalgaon APMC",
                                      100, 20)


def test_unknown_crop_raises_value_error(sample_db):
    with pytest.raises(ValueError):
        SaleRepository(sample_db).add(1, 1, "Mango", "Lasalgaon APMC",
                                      100, 20)


def test_delete_farmer_with_sales_is_blocked_and_rolled_back(sample_db):
    SaleRepository(sample_db).add(1, 1, "onion", "Lasalgaon APMC", 100, 20)
    with pytest.raises(sqlite3.IntegrityError):
        FarmerRepository(sample_db).delete(1)
    assert FarmerRepository(sample_db).get(1) is not None


def test_record_payment(sample_db):
    sales = SaleRepository(sample_db)
    sid = sales.add(1, 1, "Tomato", "Lasalgaon APMC", 100, 15,
                    sale_date=date(2026, 10, 1))
    sales.record_payment(sid, date(2026, 10, 5))
    row = sample_db.query("SELECT * FROM sales WHERE sale_id = ?", (sid,))
    assert row[0]["paid_date"] == "2026-10-05"
    assert row[0]["due_date"] == "2026-10-08"
