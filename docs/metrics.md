# Metrics (test set)

| Model | PR-AUC | P@100 | P@500 | P@20% | P@30% | Accuracy | Recall |
|---|---|---|---|---|---|---|---|
| Base rate (reference) | 0.573 |  |  |  |  |  |  |
| Majority class |  |  |  |  |  | 0.573 | 1.000 |
| First Class rule |  |  |  |  |  | 0.580 | 0.267 |
| Ship-mode late rate | 0.786 | 1.000 | 1.000 | 0.954 | 0.899 | 0.696 | 0.539 |
| Logistic regression | 0.839 | 1.000 | 1.000 | 0.954 | 0.900 | 0.706 | 0.556 |
| Gradient boosting | 0.857 | 1.000 | 1.000 | 0.984 | 0.922 | 0.723 | 0.593 |

## PR-AUC by period (test set)

| Model | Before Oct 2017 (26,390 rows) | From Oct 2017 (8,193 rows) |
|---|---|---|
| Base rate (reference) | 0.572 | 0.575 |
| Ship-mode late rate | 0.785 | 0.787 |
| Logistic regression | 0.839 | 0.841 |
| Gradient boosting | 0.857 | 0.859 |
