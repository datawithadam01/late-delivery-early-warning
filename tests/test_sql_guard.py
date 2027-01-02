"""Tests for the SQL guard. They build a small temporary database, so no real data is needed."""
import sqlite3

import pytest

from src.sql_guard import GuardError, connect_read_only, run_query

ROWS = 250    # more than the 200-row limit


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    path = tmp_path_factory.mktemp("guard") / "test.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE orders_clean (order_item_id INTEGER, market TEXT, secret TEXT)")
    con.executemany("INSERT INTO orders_clean VALUES (?, ?, 'hidden')",
                    [(i, "Europe" if i % 2 else "Africa") for i in range(1, ROWS + 1)])
    # The view leaves out the secret column.
    con.execute("CREATE VIEW orders_view AS SELECT order_item_id, market FROM orders_clean")
    con.commit()
    con.close()
    return path


@pytest.mark.parametrize("sql, expected", [
    ("SELECT market FROM orders_view WHERE order_item_id = 1", [("Europe",)]),
    ("select count(*) from orders_view;", [(ROWS,)]),
    ("SELECT market, COUNT(*) FROM orders_view GROUP BY market ORDER BY market",
     [("Africa", 125), ("Europe", 125)]),
])
def test_allowed_queries(db, sql, expected):
    assert run_query(sql, db_path=db) == expected


def test_value_passed_with_question_mark(db):
    sql = "SELECT COUNT(*) FROM orders_view WHERE market = ?"
    assert run_query(sql, ["Europe"], db_path=db) == [(125,)]


@pytest.mark.parametrize("sql", [
    # changing data
    "DELETE FROM orders_view",
    "UPDATE orders_view SET market = 'x'",
    "DROP VIEW orders_view",
    "PRAGMA table_info(orders_clean)",
    # two statements
    "SELECT * FROM orders_view; DROP TABLE orders_clean",
    "SELECT 1; SELECT 2",
    # the raw table and SQLite's own tables
    "SELECT secret FROM orders_clean",
    'SELECT secret FROM "orders_clean"',
    "SELECT COUNT(*) FROM orders_clean",
    "SELECT (SELECT secret FROM orders_clean) FROM orders_view",
    "SELECT name FROM sqlite_master",
    "SELECT * FROM pragma_table_info('orders_view')",
    # pretending to be the view
    "WITH orders_view AS (SELECT secret FROM orders_clean) SELECT * FROM orders_view",
    "SELECT * FROM (WITH orders_view AS (SELECT secret FROM orders_clean) SELECT * FROM orders_view)",
    "SELECT * FROM (SELECT secret FROM orders_clean) AS orders_view",
    # a column the view does not have
    "SELECT secret FROM orders_view",
])
def test_blocked_queries(db, sql):
    with pytest.raises(GuardError):
        run_query(sql, db_path=db)


@pytest.mark.parametrize("sql", [
    "SELECT order_item_id FROM orders_view ORDER BY order_item_id DESC",
    "SELECT order_item_id FROM orders_view ORDER BY order_item_id DESC LIMIT 1000",
    # tries to close the wrapper early and comment out its LIMIT
    "SELECT order_item_id FROM orders_view ORDER BY order_item_id DESC) /*",
])
def test_never_more_than_200_rows(db, sql):
    try:
        rows = run_query(sql, db_path=db)
    except GuardError:
        return    # refusing the query is also safe
    assert len(rows) == 200
    assert rows[0] == (ROWS,)    # the sort order is kept


def test_connection_is_read_only(db):
    con = connect_read_only(db)
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        con.execute("DELETE FROM orders_clean")
    con.close()


def test_slow_query_is_stopped(db):
    # 250 x 250 x 250 x 250 = about 4 billion rows to count
    sql = "SELECT COUNT(*) FROM orders_view a, orders_view b, orders_view c, orders_view d"
    with pytest.raises(GuardError, match="interrupted"):
        run_query(sql, db_path=db, timeout=0.1)
