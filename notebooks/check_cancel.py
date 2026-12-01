import sqlite3
import pandas as pd

con = sqlite3.connect("data/orders.db")
df_all = pd.read_sql("SELECT order_id, is_cancelled FROM orders_view", con)
print(df_all.groupby("order_id")["is_cancelled"].nunique().value_counts())