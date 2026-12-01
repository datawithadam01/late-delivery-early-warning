import sys
sys.path.insert(0, "src")          # so Python can find train.py
import train as t
from sklearn.metrics import average_precision_score

df = t.load_data(t.DB_PATH)
# New yes/no feature: 1 if the order was placed at 12:00 or later, else 0
df["order_after_noon"] = (df["order_hour"] >= 12).astype(int)
tr, te = t.split(df, t.SPLIT_DATE)

t.NUMERIC = t.NUMERIC + ["order_after_noon"]      # add it to the number columns
cols = t.CATEGORICAL + t.NUMERIC

model = t.build_logreg()
model.fit(tr[cols], tr[t.TARGET])                 # learn from train only
scores = model.predict_proba(te[cols])[:, 1]
print("logreg + order_after_noon PR-AUC:", average_precision_score(te[t.TARGET], scores))