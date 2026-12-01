import sys
sys.path.insert(0, "src")          # so Python can find train.py
import train as t
from sklearn.metrics import average_precision_score

df = t.load_data(t.DB_PATH)
tr, te = t.split(df, t.SPLIT_DATE)
full_numeric = list(t.NUMERIC)     # keep a copy of the original list

def run(drop):
    """Refit boosting without the columns in `drop` and return the PR-AUC."""
    t.NUMERIC = [c for c in full_numeric if c not in drop]
    cols = t.CATEGORICAL + t.NUMERIC
    model = t.build_boosting()
    model.fit(tr[cols], tr[t.TARGET])
    scores = model.predict_proba(te[cols])[:, 1]
    return average_precision_score(te[t.TARGET], scores)

date_cols = ["order_month", "order_weekday", "order_hour"]
print("all features:       ", run([]))
print("no date features:   ", run(date_cols))
print("no items_in_order:  ", run(["items_in_order"]))
print("no date, no items:  ", run(date_cols + ["items_in_order"]))
print(tr.groupby("order_month")["is_late"].mean().round(3))
print("no order_month:  ", run(["order_month"]))
print("no order_weekday:", run(["order_weekday"]))
print("no order_hour:   ", run(["order_hour"]))
print(tr.groupby("order_hour")["is_late"].mean().round(3))
not_first = tr[tr["ship_mode"] != "First Class"]
print(not_first.groupby("order_hour")["is_late"].mean().round(3))