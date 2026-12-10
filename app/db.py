"""Database connection for Beacon (Layer 2: the only place a connection is made).

Every part of the app gets its connection from get_connection(), so every
connection is set up the same way. That matters because SQLite turns foreign
keys OFF by default, for each new connection, and forgets the setting when the
connection closes. If one connection forgot the PRAGMA, it could save a
session record for a pupil who does not exist.
"""
import sqlite3
from pathlib import Path

# database/ sits next to app/, one level above this file.
DB_DIR = Path(__file__).resolve().parent.parent / "database"


def get_connection(path):
    """Open the database at `path` (or ":memory:") with foreign keys on.

    Rows come back as sqlite3.Row, so code can say row["first_name"] instead
    of row[1]. That keeps working if a column is added to a table later.
    """
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn


def init_db(conn):
    """Create every table and view, then load the fixed reference data.

    Used by the tests, by seed_demo.py and later by the app, so there is one
    way to build a database. executescript() runs a whole .sql file at once.
    """
    conn.executescript((DB_DIR / "schema.sql").read_text())
    conn.executescript((DB_DIR / "seed_reference.sql").read_text())
