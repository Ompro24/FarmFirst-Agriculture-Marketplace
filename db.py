"""Database class: opens SQLite, switches on foreign keys, runs schema.sql
and gives a safe transaction (commit on success, rollback on error)."""
import sqlite3
from contextlib import contextmanager

from config import DB_PATH, SCHEMA_PATH, get_logger

log = get_logger(__name__)


class Database:
    def __init__(self, path=DB_PATH):
        # path can be a file or ":memory:" (used by the tests)
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row  # rows behave like dicts
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.create_schema()

    def create_schema(self):
        self.conn.executescript(SCHEMA_PATH.read_text())

    @contextmanager
    def transaction(self):
        """Use as: with db.transaction() as cur: ...
        Everything inside is saved together, or nothing is saved."""
        cur = self.conn.cursor()
        try:
            yield cur
            self.conn.commit()
        except Exception as err:
            self.conn.rollback()
            log.error("Transaction rolled back: %s", err)
            raise

    def query(self, sql, params=()):
        """Run a SELECT and return all rows."""
        return self.conn.execute(sql, params).fetchall()

    def close(self):
        self.conn.close()
