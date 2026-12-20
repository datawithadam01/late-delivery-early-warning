"""Numbers for review points 5 and 6: the mix before/after Oct 2017, and calibration
(bin table, Brier score, expected calibration error). Test set."""
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "src"))
from train import (load_data, split, build_logreg, shipmode_scores, DB_PATH,
                   MODEL_PATH, SPLIT_DATE, OCT_2017, CATEGORICAL, NUMERIC, TARGET)

df = load_data(DB_PATH)
train, test = split(df, SPLIT_DATE)
test = test.copy()
y = test[TARGET].to_numpy()
X_cols = CATEGORICAL + NUMERIC

boost = joblib.load(MODEL_PATH).predict_proba(test[X_cols])[:, 1]
logreg = build_logreg().fit(train[X_cols], train[TARGET])
logreg_score = logreg.predict_proba(test[X_cols])[:, 1]

# --- Point 5: the mix before and from Oct 2017 (share of items) ---
test["period"] = np.where(test["order_date"] >= OCT_2017, "from Oct 2017", "before Oct 2017")
for col in ["ship_mode", "market"]:
    print(f"\n=== {col} mix by period (share of items) ===")
    print(pd.crosstab(test["period"], test[col], normalize="index").round(3))

print("\n=== Late rate by ship mode in the TEST set ===")
print(test.groupby("ship_mode")[TARGET].mean().round(3))

# --- Point 6: calibration ---
print("\n=== Brier score (lower is better) ===")
print("Base rate (constant):   ", round(brier_score_loss(y, np.full(len(y), train[TARGET].mean())), 4))
print("Ship-mode late rate:    ", round(brier_score_loss(y, shipmode_scores(train, test)), 4))
print("Logistic regression:    ", round(brier_score_loss(y, logreg_score), 4))
print("Gradient boosting:      ", round(brier_score_loss(y, boost), 4))


def calibration_table(scores, name):
    bins = pd.qcut(scores, 10, duplicates="drop")
    t = (pd.DataFrame({"score": scores, "late": y, "bin": bins})
         .groupby("bin", observed=True)
         .agg(items=("late", "size"), mean_predicted=("score", "mean"), actual_late=("late", "mean")))
    t["gap"] = (t["actual_late"] - t["mean_predicted"]).abs()
    ece = (t["items"] / t["items"].sum() * t["gap"]).sum()
    print(f"\n=== Calibration bins: {name} (10 equal-size bins) ===")
    print(t.round(3).to_string(index=False))
    print(f"Expected calibration error (ECE): {ece:.4f}")


calibration_table(boost, "Gradient boosting")
calibration_table(logreg_score, "Logistic regression")
