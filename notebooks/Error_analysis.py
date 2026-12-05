import sys
from pathlib import Path
import joblib
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "src"))
from train import load_data, split, DB_PATH, MODEL_PATH, SPLIT_DATE, OCT_2017, CATEGORICAL, NUMERIC

# 1. Score the test set
df = load_data(DB_PATH)
train, test = split(df, SPLIT_DATE)
model = joblib.load(MODEL_PATH)
test = test.copy()
test["risk"] = model.predict_proba(test[CATEGORICAL + NUMERIC])[:, 1]  # column 1 = late
test["period"] = (test["order_date"] >= pd.Timestamp(OCT_2017)).map(
    {False: "before Oct 2017", True: "from Oct 2017"})

# 2. Worst mistakes
fp = test[test["is_late"] == 0].nlargest(50, "risk")    # high risk, on time
fn = test[test["is_late"] == 1].nsmallest(50, "risk")   # low risk, late

# 3-4. Compare each group with the whole test set (shares, not counts)
for col in ["ship_mode", "market", "department_name", "period"]:
    table = pd.DataFrame({
        "test_all": test[col].value_counts(normalize=True),
        "false_pos_50": fp[col].value_counts(normalize=True),
        "false_neg_50": fn[col].value_counts(normalize=True),
    }).fillna(0).round(3)
    print(f"\n=== {col} ===")
    print(table)

print("\nRisk range, false positives:", round(fp["risk"].min(), 3), "to", round(fp["risk"].max(), 3))
print("Risk range, false negatives:", round(fn["risk"].min(), 3), "to", round(fn["risk"].max(), 3))

# Session 2: risk by score band (5 equal-size bands, lowest to highest)
test["band"] = pd.qcut(test["risk"], 5, duplicates="drop")
bands = test.groupby("band", observed=True).agg(
    items=("is_late", "size"),
    late_orders=("is_late", "sum"),
    late_rate=("is_late", "mean"),
    sales=("sales", "sum"),
)
bands["share_of_all_late"] = bands["late_orders"] / bands["late_orders"].sum()
print("\n=== Risk by score band (last row = top band) ===")
print(bands.round(3))