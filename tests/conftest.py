"""Shared pytest fixtures. pytest finds this file automatically.

A fixture is set-up code a test asks for by naming it as a parameter, e.g.
def test_x(db). Each test gets a brand-new in-memory database, so no test can
be affected by data another test left behind.

Note: test_schema.py defines its own `db` fixture. A fixture defined inside a
test file overrides one with the same name here, for that file only. That is
deliberate: its tests compare rows with tuples, and sqlite3.Row (used here)
never equals a tuple.
"""
import pytest

from app.db import get_connection, init_db
from database.seed_demo import seed_demo


@pytest.fixture
def db():
    """Fresh in-memory database with the schema and reference data."""
    conn = get_connection(":memory:")
    init_db(conn)
    yield conn          # the test runs here
    conn.close()        # tidy up afterwards, even if the test failed


@pytest.fixture
def demo_db(db):
    """The `db` fixture plus the fictional demo pupils and records."""
    seed_demo(db)
    return db
