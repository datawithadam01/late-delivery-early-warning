"""Review point 1: how many late items does the model catch compared with the
simple ship-mode rule when we only check the top 20% / 30% of the test set?"""
import sys
from pathlib import Path

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "src"))
from train import (load_data, split, shipmode_scores, DB_PATH, MODEL_PATH,
                   SPLIT_DATE, CATEGORICAL, NUMERIC)

df = load_data(DB_PATH)
train, test = split(df, SPLIT_DATE)
test = test.copy()

model = joblib.load(MODEL_PATH)
model_score = model.predict_proba(test[CATEGORICAL + NUMERIC])[:, 1]
rule_score = np.asarray(shipmode_scores(train, test), dtype=float)

y = test["is_late"].to_numpy()
total_late = int(y.sum())
print(f"Test items: {len(test)}, late items: {total_late}\n")


def caught_in_top(scores, k):
    """Number of late items among the k highest-scored items (stable sort)."""
    order = np.argsort(-scores, kind="mergesort")
    return int(y[order[:k]].sum())


print(f"{'Checked':>8} {'Items':>7} {'Rule caught':>12} {'Model caught':>13} "
      f"{'Rule %':>7} {'Model %':>8} {'Extra items':>12}")
for frac in (0.20, 0.30):
    k = int(frac * len(test))
    r = caught_in_top(rule_score, k)
    m = caught_in_top(model_score, k)
    print(f"{frac:>8.0%} {k:>7} {r:>12} {m:>13} "
          f"{r / total_late:>7.1%} {m / total_late:>8.1%} {m - r:>12}")
