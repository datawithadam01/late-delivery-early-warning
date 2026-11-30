import sqlite3
import pandas as pd
from sklearn.metrics import accuracy_score, recall_score, precision_score
from sklearn.metrics import average_precision_score
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
import matplotlib.pyplot as plt
from sklearn.calibration import calibration_curve
CATEGORICAL = ["ship_mode", "customer_segment", "market", "order_region",
               "category_name", "department_name", "payment_type"]
NUMERIC = ["scheduled_days", "sales", "quantity", "discount_rate",
           "order_month", "order_weekday", "order_hour","items_in_order"]
TARGET = "is_late"

con = sqlite3.connect("data/orders.db")
df = pd.read_sql(
    "SELECT * FROM orders_view WHERE is_cancelled = 0",
    con,
    parse_dates=["order_date"],
)
df["order_month"] = df["order_date"].dt.month
df["order_weekday"] = df["order_date"].dt.day_of_week
df["order_hour"] = df["order_date"].dt.hour
df["items_in_order"] = df.groupby("order_id")["order_id"].transform("size")


SPLIT_DATE = pd.Timestamp("2017-04-22")
train = df[df["order_date"] < SPLIT_DATE]
test = df[df["order_date"] >= SPLIT_DATE]

print(len(train), len(test))
print(train["is_late"].mean(), test["is_late"].mean())
print(train["order_date"].min(), train["order_date"].max())
print(test["order_date"].min(), test["order_date"].max())

y_test = test["is_late"]
majority_pred = pd.Series(1, index=test.index)
print("majority accuracy:", accuracy_score(y_test, majority_pred))
print("majority recall:", recall_score(y_test, majority_pred))

rule_pred = (test["ship_mode"] == "First Class").astype(int)
print("first class accuracy:", accuracy_score(y_test, rule_pred))
print("first class recall:", recall_score(y_test, rule_pred))

print("first class precision:", precision_score(y_test, rule_pred))

rates = train.groupby("ship_mode")["is_late"].mean()
print(rates)

shipmode_score = test["ship_mode"].map(rates)
print(shipmode_score.head())

def precision_at_k(y_true, scores, k):
    order = scores.sort_values(ascending=False).index
    top_k = order[:k]
    return y_true.loc[top_k].mean()

print("shipmode P@100:", precision_at_k(y_test, shipmode_score, 100))
print("shipmode P@500:", precision_at_k(y_test, shipmode_score, 500))

print("shipmode PR-AUC:", average_precision_score(y_test, shipmode_score))
print("base rate:", y_test.mean())

pre = ColumnTransformer([
    ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
    ("num", StandardScaler(), NUMERIC),
])
logreg = Pipeline([("pre", pre), ("model", LogisticRegression(max_iter=1000))])

logreg.fit(train[CATEGORICAL + NUMERIC], train[TARGET])
logreg_scores = logreg.predict_proba(test[CATEGORICAL + NUMERIC])[:, 1]
print(logreg_scores[:5])

print("logreg PR-AUC:", average_precision_score(y_test, logreg_scores))
print("logreg P@100:", precision_at_k(y_test, pd.Series(logreg_scores, index=test.index), 100))
print("logreg P@500:", precision_at_k(y_test, pd.Series(logreg_scores, index=test.index), 500))

names = logreg.named_steps["pre"].get_feature_names_out()
coefs = pd.Series(logreg.named_steps["model"].coef_[0], index=names)
print(coefs.sort_values().head(8))
print(coefs.sort_values().tail(8))

pre_boost = ColumnTransformer([
    ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL),
    ("num", "passthrough", NUMERIC),
])
boost = Pipeline([("pre", pre_boost), ("model", HistGradientBoostingClassifier(random_state=42))])

boost.fit(train[CATEGORICAL + NUMERIC], train[TARGET])
boost_scores = pd.Series(boost.predict_proba(test[CATEGORICAL + NUMERIC])[:, 1], index=test.index)
print("boost PR-AUC:", average_precision_score(y_test, boost_scores))
print("boost P@100:", precision_at_k(y_test, boost_scores, 100))
print("boost P@500:", precision_at_k(y_test, boost_scores, 500))

boost.fit(train[CATEGORICAL + NUMERIC], train[TARGET])
boost_scores = pd.Series(boost.predict_proba(test[CATEGORICAL + NUMERIC])[:, 1], index=test.index)

OCT = pd.Timestamp("2017-10-01")
for name, sc in [("shipmode", shipmode_score), ("logreg", pd.Series(logreg_scores, index=test.index)), ("boost", boost_scores)]:
    for label, mask in [("before Oct 2017", test["order_date"] < OCT), ("from Oct 2017", test["order_date"] >= OCT)]:
        print(name, label, "PR-AUC:", round(average_precision_score(y_test[mask], sc[mask]), 4),
              "base rate:", round(y_test[mask].mean(), 4), "rows:", mask.sum())

        fig, ax = plt.subplots()
ax.plot([0, 1], [0, 1], "k--", label="Perfect")
for name, sc in [("Logistic regression", pd.Series(logreg_scores, index=test.index)), ("Gradient boosting", boost_scores)]:
    frac_late, mean_pred = calibration_curve(y_test, sc, n_bins=10)
    ax.plot(mean_pred, frac_late, marker="o", label=name)
ax.set_xlabel("Predicted probability of late")
ax.set_ylabel("Actual share late")
ax.set_title("Calibration (test set)")
ax.legend()
fig.savefig("docs/calibration.png", dpi=120)

bins = pd.cut(boost_scores, bins=[i / 10 for i in range(11)], include_lowest=True)
print(bins.value_counts().sort_index())