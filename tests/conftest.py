"""Shared pytest fixtures: a fresh in-memory SQLite database per test."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db import Database  # noqa: E402


@pytest.fixture
def db():
    """Empty database in RAM (":memory:") with the real schema.sql."""
    database = Database(":memory:")
    yield database
    database.close()


@pytest.fixture
def sample_db(db):
    """Database with a few crops, mandis, a farmer and a buyer."""
    with db.transaction() as cur:
        cur.executemany("INSERT INTO crops (crop_name) VALUES (?)",
                        [("Onion",), ("Tomato",)])
        cur.execute("INSERT INTO mandis (mandi_name) "
                    "VALUES ('Lasalgaon APMC')")
        cur.execute("INSERT INTO farmers VALUES "
                    "(1, 'Ramesh Patil', '9000000001', 'Niphad')")
        cur.execute("INSERT INTO buyers VALUES "
                    "(1, 'Kisan Traders', '8000000001', 'Trader')")
    return db
