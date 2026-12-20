"""Shared feature code, used by training (src/train.py) and by the API.

There is ONE copy of the feature rules here. If training and the API built features
in different ways (for example, a different weekday numbering), the model would get
wrong inputs and give wrong scores without any error. This is called train/serve skew.
"""
import sqlite3
from pathlib import Path

import pandas as pd

# --- Paths ---
ROOT = Path(__file__).resolve().parent.parent      # the repo folder (one level above src)
DB_PATH = ROOT / "data" / "orders.db"

# --- The allowlist: the ONLY columns the model may see ---
# Word columns (text labels). They get one-hot encoding later.
CATEGORICAL = ["ship_mode", "customer_segment", "market", "order_region",
               "category_name", "department_name", "payment_type"]
# Number columns. They get scaled later (for logistic regression).
NUMERIC = ["scheduled_days", "sales", "quantity", "discount_rate",
           "order_month", "order_weekday", "order_hour"]
FEATURES = CATEGORICAL + NUMERIC     # the exact columns, in the exact order, the model expects
# The column we want to predict (1 = late, 0 = on time)
TARGET = "is_late"

# --- The leakage list: columns that must NEVER be a feature ---
# Built from the DROP (leakage) and TARGET rows of docs/leakage_audit.md.
# tests/test_features.py checks that FEATURES and LEAKAGE share nothing.
LEAKAGE = ["ship_date", "actual_days", "delivery_status", "late_flag_source",
           "is_cancelled", "is_late"]


def add_time_features(df):
    """Add month, weekday and hour, built from order_date. Returns a new table."""
    df = df.copy()
    df["order_month"] = df["order_date"].dt.month
    df["order_weekday"] = df["order_date"].dt.day_of_week    # Monday = 0
    df["order_hour"] = df["order_date"].dt.hour
    return df


def load_data(db_path):
    """Load the non-cancelled orders from the database and add the feature columns."""
    con = sqlite3.connect(db_path)    # open the database file

    # Run the SQL and put the result in a table called df.
    # WHERE is_cancelled = 0  -> leave out cancelled items.
    # parse_dates             -> treat order_date as a real date, not text.
    df = pd.read_sql(
        "SELECT * FROM orders_view WHERE is_cancelled = 0",
        con,
        parse_dates=["order_date"],
    )

    con.close()    # we are done reading, so close the database file

    return add_time_features(df)    # hand the finished table back to whoever called the function
