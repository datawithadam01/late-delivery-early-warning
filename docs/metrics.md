# Metrics (test set)

| Model | PR-AUC | P@100 | P@500 | P@20% | P@30% | Accuracy | Recall |
|---|---|---|---|---|---|---|---|
| Base rate (reference) | 0.573 |  |  |  |  |  |  |
| Majority class |  |  |  |  |  | 0.573 | 1.000 |
| First Class rule |  |  |  |  |  | 0.580 | 0.267 |
| Ship-mode late rate | 0.786 | 1.000 | 1.000 | 0.954 | 0.899 | 0.696 | 0.539 |
| Ship-mode late rate (random ties) | 0.837 | 1.000 | 1.000 | 0.952 | 0.903 | 0.696 | 0.539 |
| Logistic regression | 0.839 | 1.000 | 1.000 | 0.954 | 0.900 | 0.706 | 0.556 |
| Gradient boosting | 0.857 | 1.000 | 1.000 | 0.984 | 0.922 | 0.723 | 0.593 |

## PR-AUC by period (test set)

| Model | Before Oct 2017 (26,390 rows) | From Oct 2017 (8,193 rows) |
|---|---|---|
| Base rate (reference) | 0.572 | 0.575 |
| Ship-mode late rate | 0.785 | 0.787 |
| Ship-mode late rate (random ties) | 0.836 | 0.840 |
| Logistic regression | 0.839 | 0.841 |
| Gradient boosting | 0.857 | 0.859 |

## PR-AUC gaps with 95% ranges (200 bootstrap draws over orders)

| Comparison | PR-AUC gap | 95% range |
|---|---|---|
| Gradient boosting minus Logistic regression | 0.018 | 0.014 to 0.021 |
| Gradient boosting minus Ship-mode late rate (random ties) | 0.020 | 0.017 to 0.023 |
| Logistic regression minus Ship-mode late rate (random ties) | 0.002 | -0.000 to 0.005 |
