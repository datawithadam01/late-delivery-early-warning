"""Tests for the data layer. They need the database: run `python src/ingest.py` first."""
import sqlite3

import pytest

from src.features import DB_PATH

pytestmark = pytest.mark.skipif(not DB_PATH.exists(),
                                reason="database missing: run python src/ingest.py first")

EXPECTED_COLUMNS = [
    "order_item_id", "order_id", "order_date", "ship_date", "ship_mode", "scheduled_days",
    "actual_days", "is_cancelled", "is_late", "delivery_status", "late_flag_source", "sales",
    "quantity", "discount_rate", "item_profit", "customer_segment", "market", "order_region",
    "order_country", "category_name", "department_name", "payment_type",
]


@pytest.fixture(scope="module")
def con():
    connection = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)    # read-only
    yield connection
    connection.close()


def test_orders_view_row_count(con):
    count = con.execute("SELECT COUNT(*) FROM orders_view").fetchone()[0]
    assert count == 180_519


def test_orders_view_columns(con):
    columns = [row[1] for row in con.execute("PRAGMA table_info(orders_view)")]
    assert columns == EXPECTED_COLUMNS


def test_late_rate_of_non_cancelled_items(con):
    rate = con.execute("SELECT AVG(is_late) FROM orders_view WHERE is_cancelled = 0").fetchone()[0]
    assert rate == pytest.approx(0.5729, abs=0.0005)
