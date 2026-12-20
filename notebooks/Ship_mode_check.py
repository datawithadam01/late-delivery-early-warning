import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "src"))
from train import load_data, DB_PATH

df = load_data(DB_PATH)  # all non-cancelled items, as in train.py

# 1. Late rate per ship mode (all data)
print(df.groupby("ship_mode")["is_late"].mean().round(3))

# 2. Scheduled days vs actual days, per ship mode
print(pd.crosstab([df["ship_mode"], df["scheduled_days"]], df["actual_days"]))