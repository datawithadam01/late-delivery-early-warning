# --- Imports: tools we need ---
import sqlite3            # lets Python open the database file
import pandas as pd       # tables (DataFrames)
from sklearn.metrics import (accuracy_score, average_precision_score,
                             recall_score)
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
import os
import joblib       # saves and loads Python objects (installed with scikit-learn)

# --- Settings (constants) ---
# Written in CAPITAL LETTERS at the top, so we change a setting in one place only.
DB_PATH = "data/orders.db"                 # where the database file is
SPLIT_DATE = pd.Timestamp("2017-04-22")    # before this date = train, from this date = test
RANDOM_STATE = 42                          # a fixed number, so results are the same every run

# --- The allowlist: the ONLY columns the model may see ---
# Word columns (text labels). They get one-hot encoding later.
CATEGORICAL = ["ship_mode", "customer_segment", "market", "order_region",
               "category_name", "department_name", "payment_type"]
# Number columns. They get scaled later (for logistic regression).
NUMERIC = ["scheduled_days", "sales", "quantity", "discount_rate",
           "order_month", "order_weekday", "order_hour"]
# The column we want to predict (1 = late, 0 = on time)
TARGET = "is_late"


def load_data(db_path):
    """Load the orders from the database and add the new feature columns."""
    con = sqlite3.connect(db_path)    # open the database file

    # Run the SQL and put the result in a table called df.
    # WHERE is_cancelled = 0  -> leave out cancelled items.
    # parse_dates             -> treat order_date as a real date, not text.
    df = pd.read_sql(
        "SELECT * FROM orders_view WHERE is_cancelled = 0",
        con,
        parse_dates=["order_date"],
    )

    df["order_month"] = df["order_date"].dt.month
    df["order_weekday"] = df["order_date"].dt.day_of_week
    df["order_hour"] = df["order_date"].dt.hour

    return df    # hand the finished table back to whoever called the function
def split(df, split_date):
    """Split the data by date: the past is train, the newest rows are test."""
    # Keep the rows ordered before the split date (the past)
    train = df[df["order_date"] < split_date]
    # Keep the rows from the split date onward (the future)
    test = df[df["order_date"] >= split_date]
    # Give both tables back. The order matters: train first, test second.
    return train, test

def precision_at_k(y_true, scores, k):
    """Share of the k highest-scored items that are really late."""
    # Sort the scores from highest to lowest and keep the row labels
    order = scores.sort_values(ascending=False).index
    # Take the labels of the first k rows (the riskiest k items)
    top_k = order[:k]
    # Look up the true answers (1 = late) for those rows and average them
    return y_true.loc[top_k].mean()


def evaluate(y_true, scores, name):
    """Compute all metrics for one model and return them as a dictionary."""
    # Turn scores into yes/no answers with the usual cutoff of 0.5
    pred = (scores >= 0.5).astype(int)
    return {
        "Model": name,
        "PR-AUC": average_precision_score(y_true, scores),   # ranking quality
        "P@100": precision_at_k(y_true, scores, 100),        # top 100 riskiest
        "P@500": precision_at_k(y_true, scores, 500),        # top 500 riskiest
        "P@20%": precision_at_k(y_true, scores, int(len(y_true) * 0.20)),   # top 20% riskiest
        "P@30%": precision_at_k(y_true, scores, int(len(y_true) * 0.30)),   # top 30% riskiest
        "Accuracy": accuracy_score(y_true, pred),            # at threshold 0.5
        "Recall": recall_score(y_true, pred),                # at threshold 0.5
    }

def build_logreg():
    """Logistic regression: one-hot encode the words, scale the numbers."""
    pre = ColumnTransformer([
        # Words -> 0/1 columns. 'ignore' = no crash on categories not seen in train.
        ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
        # Numbers -> same scale (logistic regression needs this)
        ("num", StandardScaler(), NUMERIC),
    ])
    # Chain: preprocessing first, then the model
    return Pipeline([("pre", pre), ("model", LogisticRegression(max_iter=1000))])


def build_boosting():
    """Gradient boosting: same words handling, numbers pass through (no scaler needed)."""
    pre = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL),
        ("num", "passthrough", NUMERIC),   # leave the numbers as they are
    ])
    # random_state makes the result the same on every run
    return Pipeline([("pre", pre),
                     ("model", HistGradientBoostingClassifier(random_state=RANDOM_STATE))])

def baselines(train, test):
    """Score the three simple baselines on the test set. Returns a list of rows."""
    y = test[TARGET]            # the true answers for the test rows
    rows = []

    # Baseline 1: majority class. Say "late" (1) for every item.
    pred = pd.Series(1, index=test.index)
    rows.append({"Model": "Majority class", "PR-AUC": None, "P@100": None, "P@500": None,
                 "Accuracy": accuracy_score(y, pred), "Recall": recall_score(y, pred)})
    # PR-AUC and P@k are left empty (None): it gives only one score, so it cannot rank.

    # Baseline 2: First Class rule. Say "late" only if the ship mode is First Class.
    pred = (test["ship_mode"] == "First Class").astype(int)
    rows.append({"Model": "First Class rule", "PR-AUC": None, "P@100": None, "P@500": None,
                 "Accuracy": accuracy_score(y, pred), "Recall": recall_score(y, pred)})

    # Baseline 3: late rate per ship mode, learned from TRAIN only.
    rates = train.groupby("ship_mode")[TARGET].mean()
    scores = test["ship_mode"].map(rates)       # each test item gets its ship mode's rate
    rows.append(evaluate(y, scores, "Ship-mode late rate"))

    return rows

def to_markdown(table):
    """Turn a DataFrame into a markdown table (text), rounded to 3 decimals."""
    cols = list(table.columns)
    lines = ["| " + " | ".join(cols) + " |",       # header row
             "|" + "---|" * len(cols)]              # line under the header
    for _, row in table.iterrows():
        cells = []
        for v in row:
            if isinstance(v, str):
                cells.append(v)                      # text stays as it is
            elif pd.isna(v):
                cells.append("")                     # empty cell
            else:
                cells.append(f"{v:.3f}")             # number with 3 decimals
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main():
    """Run the whole project: load, split, score baselines, fit models, print the table."""
    df = load_data(DB_PATH)
    train, test = split(df, SPLIT_DATE)
    y_test = test[TARGET]
    X_cols = CATEGORICAL + NUMERIC        # the allowlist

    # Row 1: the base rate, for reference (share of late items in the test set)
    rows = [{"Model": "Base rate (reference)", "PR-AUC": y_test.mean()}]
    # Rows 2 to 4: the three baselines
    rows += baselines(train, test)

    # Rows 5 and 6: the two models. Keep the fitted models, we save one later.
    fitted = {}
    for name, model in [("Logistic regression", build_logreg()),
                        ("Gradient boosting", build_boosting())]:
        model.fit(train[X_cols], train[TARGET])                  # learn from train only
        scores = pd.Series(model.predict_proba(test[X_cols])[:, 1], index=test.index)
        rows.append(evaluate(y_test, scores, name))
        fitted[name] = model

    # Put all rows in one table, with the columns in a fixed order
    table = pd.DataFrame(rows, columns=["Model", "PR-AUC", "P@100", "P@500",
                                        "Accuracy", "Recall"])
    table = pd.DataFrame(rows, columns=["Model", "PR-AUC", "P@100", "P@500", "P@20%", "P@30%",
                                        "Accuracy", "Recall"])
    md = to_markdown(table)
    print(md)

    # Save the table as a file for the docs folder
    with open("docs/metrics.md", "w") as f:
        f.write("# Metrics (test set)\n\n" + md + "\n")

            # Pick the best model: highest PR-AUC first, then highest P@500 if tied
    models_only = table[table["Model"].isin(fitted)]    # keep only the two real models
    best_name = models_only.sort_values(["PR-AUC", "P@500"], ascending=False).iloc[0]["Model"]

    # Save the best fitted model to a file
    os.makedirs("models", exist_ok=True)                # make the folder if it is missing
    joblib.dump(fitted[best_name], "models/risk_model.joblib")
    print("Saved best model:", best_name)


# This block runs only when you run this file directly: python src\train.py
# It is a quick test of load_data. We will replace it with main() later.
if __name__ == "__main__":
    main()
    

