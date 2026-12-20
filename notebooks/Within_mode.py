"""Review point 7: what does the model add INSIDE each ship mode? Also checks
whether the baseline's PR-AUC is held down by tied scores. Test set only."""
import sys
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import average_precision_score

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

# 1. Sanity check: should reproduce the report (0.857 and 0.786)
print("=== Overall PR-AUC (should match the report) ===")
print("Model:               ", round(average_precision_score(y, model_score), 3))
print("Ship-mode baseline:  ", round(average_precision_score(y, rule_score), 3))

# 2. Inside each ship mode
print("\n=== Inside each ship mode (test) ===")
print(f"{'Ship mode':<16}{'Items':>7}{'Base rate':>11}{'Model PR-AUC':>14}")
for mode in ["First Class", "Same Day", "Second Class", "Standard Class"]:
    m = (test["ship_mode"] == mode).to_numpy()
    base = y[m].mean()
    ap = average_precision_score(y[m], model_score[m])
    print(f"{mode:<16}{m.sum():>7}{base:>11.3f}{ap:>14.3f}")

# 3. Baseline with ties broken at random (20 runs)
rng = np.random.default_rng(42)
tie_free = [average_precision_score(y, rule_score + rng.uniform(0, 1e-6, len(y)))
            for _ in range(20)]
print("\n=== Does the way ties are scored matter? ===")
print("Ship-mode baseline, random tie-breaking (mean of 20):", round(float(np.mean(tie_free)), 3))

# 4. A rule with no model: ship mode + Same Day noon cut-off
rule2 = rule_score.copy()
sd = (test["ship_mode"] == "Same Day").to_numpy()
rule2[sd] = (test["order_hour"].to_numpy()[sd] >= 12).astype(float)
rule2_runs = [average_precision_score(y, rule2 + rng.uniform(0, 1e-6, len(y)))
              for _ in range(20)]
print("Ship mode + Same Day noon rule, random ties (mean of 20):", round(float(np.mean(rule2_runs)), 3))
print("Model:", round(average_precision_score(y, model_score), 3))
