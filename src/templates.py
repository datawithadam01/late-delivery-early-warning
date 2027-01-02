"""The 10 fixed question templates. There is no free-text SQL.

Each function builds one fixed query and runs it through the SQL guard.
Column names come from an allowlist. Values are passed with ?.
Late-rate and volume queries leave out cancelled items.
"""
from datetime import date

from src.features import DB_PATH
from src.sql_guard import MAX_ROWS, run_query

# The only columns a question may group or filter by.
COLUMNS = (
    "ship_mode",
    "market",
    "order_region",
    "order_country",
    "department_name",
    "category_name",
    "customer_segment",
    "payment_type",
)
MIN_ITEMS = 100  # worst_rate_by skips groups smaller than this


def check_column(column):
    """A column name cannot be passed with ?, so it must be on the allowlist."""
    if column not in COLUMNS:
        raise ValueError(f"column not allowed: {column}")
    return column


def check_n(n):
    if not isinstance(n, int) or not 1 <= n <= MAX_ROWS:
        raise ValueError(f"n must be a whole number from 1 to {MAX_ROWS}")
    return n


def late_rate_by(column, db_path=DB_PATH):
    """(group, late_rate), highest rate first."""
    column = check_column(column)
    sql = f"""SELECT {column}, ROUND(AVG(is_late), 3) FROM orders_view
        WHERE is_cancelled = 0 GROUP BY {column} ORDER BY AVG(is_late) DESC"""
    return run_query(sql, db_path=db_path)


def late_count_by(column, db_path=DB_PATH):
    """(group, late_items), most late items first."""
    column = check_column(column)
    sql = f"""SELECT {column}, SUM(is_late) FROM orders_view
        WHERE is_cancelled = 0 GROUP BY {column} ORDER BY SUM(is_late) DESC"""
    return run_query(sql, db_path=db_path)


def top_n_late_by(column, n, db_path=DB_PATH):
    """The n groups with the most late items."""
    column = check_column(column)
    sql = f"""SELECT {column}, SUM(is_late) FROM orders_view
        WHERE is_cancelled = 0 GROUP BY {column} ORDER BY SUM(is_late) DESC LIMIT ?"""
    return run_query(sql, (check_n(n),), db_path=db_path)


def late_sales_by(column, db_path=DB_PATH):
    """(group, sales value of late items), highest first."""
    column = check_column(column)
    sql = f"""SELECT {column}, ROUND(SUM(sales), 2) FROM orders_view
        WHERE is_cancelled = 0 AND is_late = 1 GROUP BY {column} ORDER BY SUM(sales) DESC"""
    return run_query(sql, db_path=db_path)


def late_rate_for(column, value, db_path=DB_PATH):
    """(items, late_rate) for one value. Capital letters and extra spaces are ignored."""
    column = check_column(column)
    # Some values have extra spaces, so both sides are cleaned the same way.
    sql = f"""SELECT COUNT(*), ROUND(AVG(is_late), 3) FROM orders_view
        WHERE is_cancelled = 0
        AND TRIM(REPLACE({column}, '  ', ' ')) = TRIM(REPLACE(?, '  ', ' ')) COLLATE NOCASE"""
    return run_query(sql, (value,), db_path=db_path)


def worst_rate_by(column, n, db_path=DB_PATH):
    """(group, items, late_rate) for the n groups with the highest late rate."""
    column = check_column(column)
    sql = f"""SELECT {column}, COUNT(*), ROUND(AVG(is_late), 3) FROM orders_view
        WHERE is_cancelled = 0 GROUP BY {column} HAVING COUNT(*) >= {MIN_ITEMS}
        ORDER BY AVG(is_late) DESC LIMIT ?"""
    return run_query(sql, (check_n(n),), db_path=db_path)


def monthly_trend(year, db_path=DB_PATH):
    """(month, late_rate) for each month of one year."""
    sql = """SELECT strftime('%m', order_date) AS month, ROUND(AVG(is_late), 3) FROM orders_view
        WHERE is_cancelled = 0 AND strftime('%Y', order_date) = ?
        GROUP BY month ORDER BY month"""
    return run_query(sql, (str(year),), db_path=db_path)


def late_rate_range(start, end, db_path=DB_PATH):
    """(items, late_rate) from start up to, but not including, end. Dates are 'YYYY-MM-DD'."""
    # fromisoformat raises ValueError if the text is not a real date.
    start, end = date.fromisoformat(start), date.fromisoformat(end)
    sql = """SELECT COUNT(*), ROUND(AVG(is_late), 3) FROM orders_view
        WHERE is_cancelled = 0 AND order_date >= ? AND order_date < ?"""
    return run_query(sql, (start.isoformat(), end.isoformat()), db_path=db_path)


def avg_days_by(column, db_path=DB_PATH):
    """(group, average actual days, average scheduled days)."""
    column = check_column(column)
    sql = f"""SELECT {column}, ROUND(AVG(actual_days), 2), ROUND(AVG(scheduled_days), 2)
        FROM orders_view WHERE is_cancelled = 0 GROUP BY {column} ORDER BY {column}"""
    return run_query(sql, db_path=db_path)


def volume_by(column, db_path=DB_PATH):
    """(group, items), largest first."""
    column = check_column(column)
    sql = f"""SELECT {column}, COUNT(*) FROM orders_view
        WHERE is_cancelled = 0 GROUP BY {column} ORDER BY COUNT(*) DESC"""
    return run_query(sql, db_path=db_path)
