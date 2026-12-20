"""Review point 3: is the order-hour effect real inside each ship mode, or only
a mix effect? Uses TRAIN data only, so no new decisions are made on the test set."""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "src"))
from train import load_data, split, DB_PATH, SPLIT_DATE

df = load_data(DB_PATH)
train, _ = split(df, SPLIT_DATE)
train = train.copy()
train["after_noon"] = train["order_hour"] >= 12

# 1. Late rate before / after noon, per ship mode
print("=== Late rate before vs after noon (train) ===")
print(train.pivot_table(index="ship_mode", columns="after_noon",
                        values="is_late", aggfunc="mean").round(3))

# 2. Share of each ship mode before / after noon (the mix)
print("\n=== Ship-mode mix before vs after noon (share of items) ===")
print(pd.crosstab(train["after_noon"], train["ship_mode"], normalize="index").round(3))

# 3. Late rate by hour for the two big ship modes without a fixed outcome
print("\n=== Late rate by hour (train) ===")
sub = train[train["ship_mode"].isin(["Standard Class", "Second Class", "Same Day"])]
rates = sub.pivot_table(index="order_hour", columns="ship_mode",
                        values="is_late", aggfunc="mean").round(3)
counts = sub.pivot_table(index="order_hour", columns="ship_mode",
                         values="is_late", aggfunc="size")
print(rates.join(counts, rsuffix=" (n)"))
