# Late-Delivery Risk Model: Evaluation Report

**In short:** if a team checks only the riskiest 20% of items, about 98% of what it checks really is late, and it finds about a third (34.3%) of all late items. A simple rule that uses ship mode alone finds almost the same share (33.3%). The model adds one extra rule that I could identify: Same Day orders placed after noon are late. It learned nothing useful inside Second Class and Standard Class, where the data looks random. The rest of this report shows how I checked this.

## 1. Problem

When a customer places an order, can we tell which order items will be delivered late? This report evaluates a model that gives each order item a risk score between 0 and 1 at the moment the order is placed. The goal is to let a team check the highest-risk items first.

## 2. Data

- Dataset: the public DataCo supply chain dataset, 180,519 order items from January 2015 to January 2018.
- Unit of analysis: one order item (one line of an order), not one whole order.
- Cancelled items have no delivery outcome, so they are removed. This leaves 172,765 items.
- Overall, 57.29% of items are late. Late means the real shipping time was longer than the scheduled time.

## 3. Leakage audit

Leakage means using information that would not be known when the order is placed. It makes a model look great in testing and fail in real use. The full audit is in [`leakage_audit.md`](leakage_audit.md). These columns were removed:

| Column | Why it was removed |
|---|---|
| `ship_date` | Known only after the item ships |
| `actual_days` | The real shipping time. The late label is computed from it |
| `delivery_status` | Contains the answer ("late delivery") |
| `late_flag_source` | The dataset's own late flag, a copy of the answer |
| `is_cancelled` | Used only to filter cancelled items out. Not a feature |

Dropped as unsafe or unhelpful (not leakage): `item_profit` (timing unclear), `order_country` (about 160 values), `order_id` and `order_item_id`. `scheduled_days` is kept because it is known at order time. It is fixed per ship mode, so it carries the same information as `ship_mode`.

Final features: ship mode, customer segment, market, order region, category, department, payment type, scheduled days, sales, quantity, discount rate, and the order's month, weekday and hour.

## 4. Split

Training data is every item ordered before 22 April 2017 (138,182 items). Test data is every item from 22 April 2017 on (34,583 items). The split is by time, not random, because the model must predict future orders from past ones. A random split would let the model see the future during training and give flattering results. The late rate is almost the same in both parts: 57.29% in train and 57.30% in test.

## 5. Results

Metrics on the test set (34,583 items):

| Model | PR-AUC | P@100 | P@500 | P@20% | P@30% |
|---|---|---|---|---|---|
| Base rate (reference) | 0.573 | | | | |
| Ship-mode late rate | 0.786 | 1.000 | 1.000 | 0.954 | 0.899 |
| Ship-mode late rate (random ties) | 0.837 | 1.000 | 1.000 | 0.952 | 0.903 |
| Ship mode + Same Day noon rule, random ties (separate check, mean of 20 runs) | 0.856 | | | | |
| Logistic regression | 0.839 | 1.000 | 1.000 | 0.954 | 0.900 |
| Gradient boosting | 0.857 | 1.000 | 1.000 | 0.984 | 0.922 |

How to read it: PR-AUC measures how well the model ranks late items above on-time items (the base rate is the score of random guessing). P@k is the share of the top-k scored items that are really late. P@20% means the top 20% of the test set (6,916 items). Accuracy and recall at a 0.5 cut-off are in `docs/metrics.md`. They are left out here because the team works through a ranked list, not a yes/no cut-off. The two rules that give only yes/no answers (majority class, accuracy 0.573; First Class rule, accuracy 0.580 and recall 0.267) cannot rank, so they appear only in `docs/metrics.md`.

**Summary:** a simple rule based on ship mode is already very strong, and the model adds almost nothing beyond it. The ship-mode baseline scores a PR-AUC of 0.786 in the table above, but that figure is held down because every item in a ship mode gets the same score, and tied scores count against the baseline. When the ties are broken at random, the same baseline scores **0.837**. This is the fairer comparison. Against it, gradient boosting (0.857) adds 0.020 (bootstrap 95% range 0.017 to 0.023), and logistic regression (0.839) adds 0.002, which is not clearly different from zero (range -0.000 to 0.005). Comparing with the tied baseline made these gaps look about three times larger (0.07 and 0.05). In the top 20% of the ranking, boosting is 98.4% correct against 95.2% for the fair baseline, and the model catches only about 1 point more of the late items than the ship-mode rule (see section 6).

*Note: gaps are computed from unrounded values, so they can differ by 0.001 from a subtraction of the rounded table.*

**Where the gain comes from:** almost all of it is one simple rule. Same Day items ordered before 12:00 are 0% late and those ordered from 12:00 on are 100% late (checked on the training data). A rule with no model, "ship mode plus the Same Day noon cut-off", scores 0.856 (checked in a separate script, `notebooks/Within_mode.py`), against 0.857 for gradient boosting. Removing `order_hour` drops boosting from 0.857 to 0.836, about the same as the fair baseline (0.837). Removing month or weekday changes nothing. Second Class and Standard Class show no hour effect (about 80% and 40% late before and after noon). Logistic regression gains only about 0.002, most likely because it cannot combine ship mode and hour (I did not test an interaction term). Inside each ship mode on the test set, the model's PR-AUC is 1.000 in Same Day, 0.808 against a base rate of 0.798 in Second Class, and 0.392 against 0.394 in Standard Class. First Class is always late, so its score of 1.000 means nothing.

P@100 and P@500 are 1.000 for all ranking models because the top of every list is First Class items, which are always late. They cannot separate the models, so P@20% and P@30% are used instead. I checked why. Every First Class item is scheduled for 1 day and takes exactly 2 days, so every one is 1 day late. This is a pattern in the data, not something the model learns. It is also why the top of every ranking is First Class. First Class items are 100% late in the test set too (5,294 items).

## 6. Risk by score band

The test set is cut into five bands of nearly equal size by risk score. This answers the client's question: "If I only check the top band, how many late items do I catch?"

| Band | Items | Late rate | Share of all late items |
|---|---|---|---|
| 1 (lowest risk) | 6,921 | 33.9% | 11.8% |
| 2 | 6,919 | 39.9% | 13.9% |
| 3 | 6,910 | 39.8% | 13.9% |
| 4 | 6,916 | 74.5% | 26.0% |
| 5 (highest risk) | 6,917 | 98.4% | 34.3% |

Checking only the top band means looking at 20% of the items. 98.4% of them are really late, and together they hold 34.3% of all late items. Checking the top two bands (40% of items) catches 60.3% of late items. Bands 2 and 3 have almost the same late rate (39.9% and 39.8%), so the model cannot separate the items in them, and they are effectively one group. The sales value of the items is about $1.55 million to $1.66 million in every band over the 9-month test period, so it does not separate the bands. It is also not money lost, because the cost of lateness is unknown.

*Note: the bands have 6,910 to 6,921 items rather than exactly 6,917 each, because items with equal scores cannot be split. The top 20% in section 5 is 6,916 items (20% of 34,583, rounded down), one fewer than band 5.*

**Compared with a simple rule.** The same question asked of a rule with no model: flag items by ship mode only (First Class first, then Second Class, and so on). Numbers are on the test set, which has 19,817 late items.

| Share of test set checked | Items checked | Late items caught by ship-mode rule | Late items caught by model | Extra from the model |
|---|---|---|---|---|
| Top 20% | 6,916 | 6,597 (33.3%) | 6,803 (34.3%) | 206 items (1.0 point) |
| Top 30% | 10,374 | 9,322 (47.0%) | 9,563 (48.3%) | 241 items (1.3 points) |

Almost all of what the top band catches comes from ship mode alone. The model adds about 1 point on top of it.

## 7. Calibration

![Calibration plot](calibration.png)

Calibration asks whether a predicted risk of 0.7 means about 70% of those items are really late. The plot uses 10 equal-size bins (3,454 to 3,461 items each, except the top two bins).

- **Gradient boosting** is close to the diagonal. The largest gap between predicted and actual is 4.5 points, and the average gap is 1.3 points.
- **Logistic regression** is further off. In the bin around a predicted 0.61, the actual late rate is 0.72, an 11-point miss, and its average gap is 3.4 points.
- **A limit:** the scores cluster. Five of the ten bins sit between 0.38 and 0.44 and none between 0.44 and 0.70, because predictions mostly follow ship mode. So calibration in the middle of the range cannot be judged from this test set.

| Model | Brier score (lower is better) | Average calibration gap (ECE) |
|---|---|---|
| Base rate (constant) | 0.2447 | |
| Ship-mode late rate | 0.1879 | |
| Logistic regression | 0.1877 | 0.0339 |
| Gradient boosting | 0.1751 | 0.0127 |

The Brier score is the average squared error of the predicted probabilities. Logistic regression is no better than the ship-mode rule on it, and boosting is the only model that improves on it (computed in `notebooks/Report_checks.py`).

## 8. Segments

| Model | Before Oct 2017 (26,390 items) | From Oct 2017 (8,193 items) |
|---|---|---|
| Base rate | 0.572 | 0.575 |
| Ship-mode late rate | 0.785 | 0.787 |
| Ship-mode late rate (random ties) | 0.836 | 0.840 |
| Logistic regression | 0.839 | 0.841 |
| Gradient boosting | 0.857 | 0.859 |

The cut-off date comes from the data check in Step 1, which found that the markets and departments in the data change from October 2017. I expected the later period to be harder. It is not: scores are about the same in both periods. This is the mix of the test items in each period:

| Share of items | Before Oct 2017 | From Oct 2017 |
|---|---|---|
| First Class | 15.4% | 15.2% |
| Same Day | 5.4% | 5.4% |
| Second Class | 19.4% | 19.7% |
| Standard Class | 59.8% | 59.7% |
| Europe | 64.9% | 34.3% |
| LATAM | 35.1% | 0.0% |
| Pacific Asia | 0.0% | 65.7% |

The ship-mode mix is almost identical in the two periods, and ship mode carries most of the signal. The market mix is completely different (LATAM only before October 2017, Pacific Asia only from then) and that makes no difference to the scores, which suggests the model gets nothing useful from market.

## 9. Error analysis

I looked at the 50 worst false alarms (high risk, on time) and the 50 worst misses (low risk, late) and compared them with the whole test set.

- All 50 worst false alarms are Second Class items (19.5% of the test set), with risk 0.85 to 0.88. 44% are in Pacific Asia (15.6% of the test set) and 58% are from October 2017 on (23.7% of the test set).
- All 50 worst misses are Standard Class items (59.8% of the test set), with risk 0.21 to 0.27. 62% are in LATAM (26.8% of the test set).
- The model cannot separate these because, inside one ship mode, it has little extra information. Standard Class is late about 40% of the time and Second Class about 80%, so the model gives most items in each group a similar score. PR-AUC inside each ship mode confirms this (section 5): 0.808 against a base rate of 0.798 in Second Class, and 0.392 against 0.394 in Standard Class.
- The ship-mode pattern follows partly from how the groups were picked. First Class items are never on time, so the highest-scored on-time items must be Second Class, and the lowest-scored late items must be Standard Class. The more useful finding is how little the model separates items inside these two ship modes.
- The largest false-alarm score is about 0.88 and the smallest miss score is about 0.21, so no mistake is extreme. There are no First Class or Same Day items among them.
- Market and period are tied together in the test set (LATAM appears only before October 2017 and Pacific Asia only from then, see section 8), so the Pacific Asia and October 2017 patterns above are largely one pattern seen twice. With only 50 items per group, I cannot tell whether the model scores these items higher or whether it is chance. Both are hints, not proof.

## 10. Limitations

1. **One public dataset.** The results may not carry over to another company's data.
2. **The data looks simulated.** Within Second Class and Standard Class, the real shipping days are spread almost evenly over 2 to 6 days, which is what random numbers look like. Real deliveries rarely behave this way. This limits what any model can learn, and results may not carry over to real data.
3. **The test set was used for more than model selection.** I compared two models with default settings, no tuning, and picked the better on the test set. I also looked at the test set when I chose P@20% and P@30% (after P@100 and P@500 turned out to be 1.000 for every model), when I removed features to see what matters, and when I checked the noon rule. The numbers may be slightly optimistic. Any tuning needs a separate validation period inside the training data.
4. **Almost all of the signal is ship mode.** Against a fairer baseline, the model adds about 0.02 PR-AUC, and a no-model rule (ship mode plus the Same Day noon cut-off) matches it. Inside Standard Class and Second Class the model has almost no power to tell items apart.
5. **Tied scores understate the plain ship-mode baseline.** Its PR-AUC is 0.786 with tied scores and 0.837 with ties broken at random. The tables show both. The fair version uses one random draw (seed 42), so another seed can move it by about 0.001. The noon-rule score (0.856) comes from a separate script, not from `train.py`.
6. **Item-level predictions, not order-level.** An order can have several items, and I did not score whole orders. Items in the same order probably share a delivery outcome (I did not check), so large orders count more in item-level metrics, and the real sample size is the number of orders, not items. This is why the bootstrap redraws whole orders.
7. **The model cannot know about events after the order**, such as weather, strikes or carrier problems.
8. **Error bars are limited.** Only the PR-AUC gaps have error bars, 200 bootstrap draws is few for a 95% range (1,000 or more is better), and the error-analysis groups are small (50 items each).
9. **Cancelled items are removed.** Whether an order is cancelled is only known later, so in real use cancelled orders would still be scored. The results do not cover them.
10. **"Late" is yes or no.** An item 1 day late counts the same as one 5 days late, so the model says nothing about how late an item will be.
11. **Labels near the split date.** In real use, labels for orders placed just before the split date would not exist yet, because those orders have not been delivered.
12. **Retraining.** The model here is fitted on training data only. It should be retrained on all data before real deployment.

## 11. What I would do next

- Tune the model with a validation period inside the training data and keep the test set for one final check.
- Move the Same Day noon rule and the within-ship-mode check into `train.py`, so every number in this report comes from one script.
- Use at least 1,000 bootstrap draws, and bootstrap the precision-at-k gaps too.
- Score whole orders, not only items, and retrain on all data before any real use.
