# --- Imports: tools we need ---
import sqlite3            # lets Python open the database file
from pathlib import Path
import pandas as pd       # tables (DataFrames)
import numpy as np
from sklearn.metrics import (accuracy_score, average_precision_score,
                             recall_score)
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
import joblib       # saves and loads Python objects (installed with scikit-learn)
import matplotlib.pyplot as plt
from sklearn.calibration import calibration_curve

# --- Settings (constants) ---
# Written in CAPITAL LETTERS at the top, so we change a setting in one place only.
ROOT = Path(__file__).resolve().parent.parent      # the repo folder (one level above src)
DB_PATH = ROOT / "data" / "orders.db"
METRICS_PATH = ROOT / "docs" / "metrics.md"
CALIBRATION_PATH = ROOT / "docs" / "calibration.png"
MODEL_PATH = ROOT / "models" / "risk_model.joblib"
SPLIT_DATE = pd.Timestamp("2017-04-22")    # before this date = train, from this date = test
OCT_2017 = pd.Timestamp("2017-10-01")      # the data changes from this date (Step 1 finding)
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

    con.close()    # we are done reading, so close the database file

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
    order = scores.sort_values(ascending=False, kind="mergesort").index   # stable: ties keep row order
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

def shipmode_scores(train, test):
    """Give each test item the late rate of its ship mode (rates learned from train only)."""
    rates = train.groupby("ship_mode")[TARGET].mean()
    return test["ship_mode"].map(rates)


def shipmode_scores_fair(train, test, seed=RANDOM_STATE):
    """Same late rates as shipmode_scores, but tied items are put in a random order.

    Every item of one ship mode gets the same score. PR-AUC treats tied scores as one
    block, which pulls the baseline down. A tiny random nudge (far smaller than the gaps
    between ship-mode rates) orders the tied items at random. This is the fairer baseline.
    """
    rng = np.random.default_rng(seed)
    scores = shipmode_scores(train, test)
    return scores + rng.uniform(0, 1e-6, len(scores))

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
    scores = shipmode_scores(train, test)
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

def segment_table(test, all_scores, cutoff):
    """PR-AUC for each model, separately before and from the cutoff date."""
    y = test[TARGET]
    # Two groups of test rows: before the cutoff, and from the cutoff onward
    periods = [("Before Oct 2017", test["order_date"] < cutoff),
               ("From Oct 2017", test["order_date"] >= cutoff)]
    # First row: the base rate in each period, for reference
    base = {"Model": "Base rate (reference)"}
    for label, mask in periods:
        base[f"{label} ({mask.sum():,} rows)"] = y[mask].mean()
    rows = [base]
    # One row per model: its PR-AUC inside each period
    for name, scores in all_scores.items():
        row = {"Model": name}
        for label, mask in periods:
            row[f"{label} ({mask.sum():,} rows)"] = average_precision_score(y[mask], scores[mask])
        rows.append(row)
    return pd.DataFrame(rows)

def save_calibration_plot(y_true, all_scores, path):
    """Draw whether predicted probabilities match reality, and save the picture."""
    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, 1], "k--", label="Perfect")       # the honest-model diagonal
    for name in ["Logistic regression", "Gradient boosting"]:
        # strategy="quantile": each bin holds about the same number of items
        frac_late, mean_pred = calibration_curve(y_true, all_scores[name],
                                                 n_bins=10, strategy="quantile")
        ax.plot(mean_pred, frac_late, marker="o", label=name)
    ax.set_xlabel("Predicted probability of late")
    ax.set_ylabel("Actual share late")
    ax.set_title("Calibration (test set, equal-size bins)")
    ax.legend()
    fig.savefig(path, dpi=120)
    plt.close(fig)                                         # free the figure from memory

def bootstrap_gap(test, scores_a, scores_b, n_boot=200, seed=RANDOM_STATE):
        """95% range of the PR-AUC gap (a minus b) when whole orders are redrawn with replacement."""
        rng = np.random.default_rng(seed)
        y = test[TARGET].to_numpy()
        a, b = scores_a.to_numpy(), scores_b.to_numpy()
        order_ids = test["order_id"].unique()
        rows_of = test.reset_index(drop=True).groupby("order_id").indices
        gaps = []
        for _ in range(n_boot):
            drawn = rng.choice(order_ids, size=len(order_ids), replace=True)
            idx = np.concatenate([rows_of[o] for o in drawn])
            gaps.append(average_precision_score(y[idx], a[idx]) - average_precision_score(y[idx], b[idx]))
        return np.percentile(gaps, [2.5, 97.5])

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
    all_scores = {"Ship-mode late rate": shipmode_scores(train, test)}   # keep every model's scores
    # The fair version of the ship-mode baseline (ties broken at random)
    fair = "Ship-mode late rate (random ties)"
    all_scores[fair] = shipmode_scores_fair(train, test)
    rows.append(evaluate(y_test, all_scores[fair], fair))

    # Rows 5 and 6: the two models. Keep the fitted models, we save one later.
    fitted = {}
    for name, model in [("Logistic regression", build_logreg()),
                        ("Gradient boosting", build_boosting())]:
        model.fit(train[X_cols], train[TARGET])                  # learn from train only
        scores = pd.Series(model.predict_proba(test[X_cols])[:, 1], index=test.index)
        all_scores[name] = scores
        rows.append(evaluate(y_test, scores, name))
        fitted[name] = model

    # Put all rows in one table, with the columns in a fixed order
    table = pd.DataFrame(rows, columns=["Model", "PR-AUC", "P@100", "P@500",
                                        "Accuracy", "Recall"])
    table = pd.DataFrame(rows, columns=["Model", "PR-AUC", "P@100", "P@500", "P@20%", "P@30%",
                                        "Accuracy", "Recall"])
    md = to_markdown(table)
    print(md)

    seg = segment_table(test, all_scores, OCT_2017)
    seg_md = to_markdown(seg)
    print(seg_md)

        # Bootstrap: is each gap real, or could it be luck? (same 200 draws for every comparison)
    comparisons = [("Gradient boosting", "Logistic regression"),
                   ("Gradient boosting", fair),
                   ("Logistic regression", fair)]
    boot_lines = []
    for a, b in comparisons:
        low, high = bootstrap_gap(test, all_scores[a], all_scores[b])
        gap = average_precision_score(y_test, all_scores[a]) - average_precision_score(y_test, all_scores[b])
        boot_lines.append(f"| {a} minus {b} | {gap:.3f} | {low:.3f} to {high:.3f} |")
    boot_md = "\n".join(["| Comparison | PR-AUC gap | 95% range |", "|---|---|---|"] + boot_lines)
    print(boot_md)

    # Save the table as a file for the docs folder
    with open(METRICS_PATH, "w") as f:        
        save_calibration_plot(y_test, all_scores, CALIBRATION_PATH)
        f.write("# Metrics (test set)\n\n" + md + "\n\n"
                "## PR-AUC by period (test set)\n\n" + seg_md + "\n\n"
                "## PR-AUC gaps with 95% ranges (200 bootstrap draws over orders)\n\n" + boot_md + "\n")
            # Pick the best model: highest PR-AUC first, then highest P@500 if tied
    models_only = table[table["Model"].isin(fitted)]    # keep only the two real models
    best_name = models_only.sort_values(["PR-AUC", "P@500"], ascending=False).iloc[0]["Model"]

    # Save the best fitted model to a file
    MODEL_PATH.parent.mkdir(exist_ok=True)                # make the folder if it is missing
    joblib.dump(fitted[best_name], MODEL_PATH)    
    print("Saved best model:", best_name)


# Run the whole project when this file is run directly: python src\train.py
if __name__ == "__main__":
    main()
    

