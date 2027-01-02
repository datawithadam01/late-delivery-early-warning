"""The SQL guard: the one safety gate for queries that answer questions.

Rules: one SELECT only, only orders_view, at most 200 rows, read-only, with a timeout.
"""
import re
import sqlite3
import time
from pathlib import Path

from src.features import DB_PATH

MAX_ROWS = 200
TIMEOUT_SECONDS = 5.0

# Words a query may never contain. Values are passed with ?, so they are not affected.
#   orders_clean  the raw table behind the view
#   sqlite_       SQLite's own internal tables
#   with          WITH can give a made-up table the name orders_view and fool the authorizer
BANNED = re.compile(r"orders_clean|sqlite_|\bwith\b")


class GuardError(Exception):
    """The query was blocked, failed or took too long."""


def authorize(action, table, column, database, view):
    """SQLite calls this before each thing a query wants to do. Anything not listed is refused."""
    if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ:
        if table == "orders_view":
            return sqlite3.SQLITE_OK
        # To answer a query on the view, SQLite reads the raw table underneath it.
        # view == "orders_view" means the view asked for the read.
        # column == "" means rows are only being counted, no column is read.
        if table == "orders_clean" and (view == "orders_view" or column == ""):
            return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def connect_read_only(db_path):
    """Open the database so that nothing can be written to it."""
    return sqlite3.connect(f"{Path(db_path).resolve().as_uri()}?mode=ro", uri=True)


def run_query(sql, params=(), db_path=DB_PATH, timeout=TIMEOUT_SECONDS):
    """Check a query, run it and return at most MAX_ROWS rows. Raises GuardError."""
    sql = sql.strip().rstrip(";").strip()
    lower = sql.lower()
    if not re.match(r"select\b", lower):
        raise GuardError("only SELECT queries are allowed")
    if BANNED.search(lower):
        raise GuardError("only orders_view may be queried, and WITH is not allowed")

    # The outer query adds the row limit. The new lines stop a -- comment from hiding it.
    limited = f"SELECT * FROM (\n{sql}\n) LIMIT {MAX_ROWS}"

    con = connect_read_only(db_path)
    try:
        con.set_authorizer(authorize)
        # Every 1000 small steps SQLite asks "should I stop?". True stops the query.
        deadline = time.monotonic() + timeout
        con.set_progress_handler(lambda: time.monotonic() > deadline, 1000)
        # execute() accepts one statement only. fetchmany is a second row limit,
        # in case a trick in the query text cuts off the LIMIT above.
        return con.execute(limited, params).fetchmany(MAX_ROWS)
    except (sqlite3.Error, sqlite3.Warning) as error:
        raise GuardError(f"query blocked or failed: {error}") from error
    finally:
        con.close()
