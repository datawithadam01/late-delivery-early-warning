# Decisions

- 15 Nov 2026: Building the risk model as the core and NL-to-SQL Q&A as a feature, not the other way round. Reason: a model with honest evaluation shows more judgment than another text-to-SQL demo.

## 15 Nov 2026: Data verified (Step 1)

- Raw file: 180,519 rows, 53 columns.
- 65,752 distinct Order Id; 180,519 distinct Order Item Id (unique key).
- Unit of analysis = order item (one row = one product line in an order). Predictions in Step 2 are per order item.
- Date format: "%m/%d/%Y %H:%M" (e.g. 1/31/2018 22:56).

## 16 Nov 2026: Late flag check

- Own rule (actual_days > scheduled_days) agrees with Late_delivery_risk on 97.55% of rows.
- All 4,423 disagreements have Delivery Status = "Shipping canceled".
- Decision: keep cancelled rows in orders_clean (Step 1 does not delete data). Exclude them from model training in Step 2, because "late" is undefined for an order that was never delivered.

## 16 Nov 2026: Late flag check

- Delivery status: Late 98,977 | Advance 41,592 | On time 32,196 | Cancelled 7,754.
- Own rule (actual_days > scheduled_days) agrees with Late_delivery_risk on 97.55% of rows.
- All 4,423 disagreements are "Shipping canceled" (rule says late, dataset says not late).
- Decision: keep all rows in orders_clean. In Step 2, exclude all 7,754 cancelled rows from training (172,765 rows remain), because "late" is undefined for an order that was never delivered.
- Note: the old project's 57.28% late rate included 4,423 cancelled rows counted as late. Excluding cancelled rows, the late rate is 57.29%.

## 16 Nov 2026: Columns dropped

- Privacy: Customer Email, Customer Password, Customer Fname, Customer Lname, Customer Street.
- Empty or mostly empty: Product Description (100% empty), Order Zipcode (86% empty), Customer Zipcode.
- Not needed for this project: Product Image, ids duplicated by other columns, latitude/longitude, city/state columns.
- Kept for Step 1 even though they leak the target: actual_days, delivery_status, late_flag_source. Step 2 decides what the model may see.

## 16 Nov 2026: ship_date is a leakage column

- Check: ship_date - order_date equals actual_days on 97.42% of rows. ship_date is effectively order_date + actual_days, so it gives away the outcome.
- Decision: ship_date is DROP for the model in Step 2. Kept in orders_clean and orders_view for reporting only.
- Step 2 will build features from an explicit allowlist of columns, not "all columns except the leaking ones".
- Leakage list so far: actual_days, delivery_status, late_flag_source, ship_date, is_late (target).

## 17 Nov 2026: Population shift from Oct 2017

- Monthly volume drops from about 5,000 to about 2,000 order items in Oct 2017 (cancelled excluded).
- From Oct 2017 only Europe and Pacific Asia appear (no Africa, LATAM, USCA); departments 11 vs 6; avg sales 296 vs 199. Late rate (57.5% vs 57.3%) and ship-mode mix are unchanged.
- About 24% of a latest-20% test set would fall in this shifted period.
- Decision for Step 2: keep the time split, report metrics separately before/after Oct 2017, use OneHotEncoder(handle_unknown="ignore"), and list the shift under limitations.

## Step 2: Risk model (2 Dec 2026)

**Split.** Train on orders before 2017-04-22 (138,182 items), test on orders from that date onward (34,583 items). This is the 80th percentile of order_date. A date split keeps items of one order together and matches real use: train on the past, predict the future. The late rate is 57.3% on both sides.

**Features.** Only columns marked KEEP in docs/leakage_audit.md are used (explicit allowlist, not "everything except leaks").
- Dropped as leakage: ship_date, actual_days, delivery_status, late_flag_source, is_cancelled.
- Dropped as unsafe or unhelpful: item_profit (timing unclear, may include later adjustments), order_country (about 160 values, many with few rows; market and order_region are used instead), IDs.
- Tested and removed: items_in_order. No order is partly cancelled, so it was safe, but dropping it changed PR-AUC by 0.0001.

**Best model: gradient boosting** (defaults, random_state=42). Chosen by PR-AUC, then P@500, not accuracy. P@100 and P@500 are 1.0 for every ranking model because the top of the list is all First Class items, which are always late. So I also report P@20% and P@30%.

**Results (test set).** Base rate 0.573. Ship-mode baseline PR-AUC 0.786, logistic regression 0.839, boosting 0.857.

**One honest line (corrected 20 Dec, see Step 3).** Ship mode alone gives most of the signal. The first comparison (boosting +0.072, logistic regression +0.054) used a baseline with tied scores, which lowers its PR-AUC. Against the fair baseline (0.837, ties broken at random), boosting adds 0.020 (95% range 0.017 to 0.023) and logistic regression adds 0.002 (-0.000 to 0.005). At the top 20% of the ranking, only boosting beats the baseline (P@20%: 0.984 against 0.952).

**Segments.** Scores are about the same before and from Oct 2017 (boosting 0.857 and 0.859), even though the data changed. Ship mode, which carries most of the signal, did not shift.

**Limitations.**
- order_hour matters because of one rule: Same Day orders placed before noon are 0% late, and from noon on 100% late (explained in Step 3). It is a rule of this dataset, and it explains almost all of boosting's gain over the fair baseline.
- The best model was picked on the test set (two models, defaults only, no tuning). Tuning later needs a validation period inside train.
- The saved model learned only up to April 2017. Retrain on all data before deploying (Step 3).
- In real use, labels for orders just before the split date would not exist yet, because delivery takes days.
- Calibration looks good where bins are large; the PR-AUC gaps are bootstrapped over orders, but P@k gaps are not.

## Step 3: Evaluation report and risk API (20 Dec 2026)

**Fallback applied.** The evaluation report was not done by 3 Dec (exams), so Step 5 ("ask" feature) uses 10 fixed question templates, not free-text SQL generation. Same SQL guard, same eval set. Upgrade to free text after launch only if everything else is live.

**"This week" in the demo is 25-31 Jan 2018.** The dataset has no open orders, so `/risk` treats the last 7 days of data (460 non-cancelled items) as this week's orders. This is NOT live data. The README must say so.

**Wording.** `/risk` reports the "sales value of flagged items", not "revenue lost", because the cost of lateness is unknown.

**The demo model is trained on data up to 21 Apr 2017.** Scoring Jan 2018 is therefore honest (unseen data). Retrain on all data before any real deployment.

**One copy of the feature code.** `src/features.py` holds the feature lists, the leakage list and `load_data`. Training and the API both import it, so they cannot build features differently (train/serve skew).

**What the evaluation found (details in docs/EVALUATION.md).**
- First Class is scheduled for 1 day and always takes exactly 2, so it is always late. That is why P@100 and P@500 are 1.0.
- The baseline was scored unfairly: tied scores lower PR-AUC. Fair baseline 0.837 (ties broken at random). The model adds 0.020, not 0.072.
- The hour effect is a noon cut-off inside Same Day (0% late before noon, 100% from noon). A no-model rule "ship mode plus Same Day noon" scores 0.856 against 0.857 for boosting.
- Inside Second Class and Standard Class the model adds almost nothing (PR-AUC 0.808 vs base rate 0.798, and 0.392 vs 0.394).
- The data looks simulated: actual shipping days are spread evenly over 2 to 6 days in Second Class and Standard Class.
- Market and period are tied together in the test set (LATAM only before Oct 2017, Pacific Asia only from then).

## Step 4: Eval question set (1 Jan 2027)

**40 questions.** 25 fit the 10 templates, 10 are harder (two filters or a ratio) and 5 must be refused. All are in `tests/eval_questions.json`; `tests/check_eval_questions.py` re-runs every SQL.

**Who wrote them.** The wording and SQL were drafted with AI (Claude) to save time, not written by hand as first planned. Every expected answer comes from running the SQL on the database.

**Rules.** Late-rate and volume questions leave out cancelled items. Rates are rounded to 3 decimals, money and days to 2.

## Step 5: SQL guard (1 Jan 2027)

**SQLite's authorizer, not sqlglot.** `src/sql_guard.py` uses the authorizer that comes with SQLite to check what a query reads. We did not use sqlglot, a library that reads SQL text. Reasons:
- SQLite itself does the check, on what the query really does. A separate library could understand a query differently from SQLite.
- It is built into Python, so there is nothing extra to install.

The authorizer is not enough alone: `WITH` can fool it. So the guard also blocks `WITH`, `orders_clean` and `sqlite_` in the query text.

**Limitation: all SQL functions are allowed.** A query with a function like `zeroblob` can use a lot of memory. The row limit does not stop this, because one row can be huge. The 10 fixed templates are safe, because we write the SQL ourselves. Fix this before allowing free-text SQL, for example by allowing only a short list of functions.

## Step 5: /ask (2 Jan 2027)

**The LLM only chooses a template.** Gemini (`gemini-3.5-flash-lite`, temperature 0) returns a template name, its arguments and "leftover". It never writes SQL. We did not use keyword rules, because they break when a question is worded differently, and we would write them while looking at the eval questions.

**Refuse when unsure.** If leftover is not empty, or the reply is not what we expect, the question is refused. The eval questions are not copied into the prompt.

**Privacy.** The question and the values of the 8 allowed columns are sent to Gemini. Order rows are not.

**Limitation.** The LLM can miss part of a question and leave "leftover" empty. Then the answer is for an easier question. The response shows the template and arguments, so a reader can check.

## Step 5: first eval result (2 Jan 2027)

**29/40 (72.5%), 0 wrong answers.** This is the first full run with `gemini-3.5-flash-lite`, with no errors. We did not change the prompt to improve the score before this run. Details are in `docs/eval_results.md`.

| Group | Pass | Why the others failed |
|---|---|---|
| template | 24/25 | Q22 was refused |
| free | 0/10 | All refused: the templates do not cover them |
| refusal | 5/5 | |

**Why Q22 failed.** "What was the late rate in January 2018?" needs `late_rate_range`. The LLM chose `monthly_trend` for 2018 and put "January" in leftover, so our code refused it. It did not answer an easier question.

**We chose not to tune the prompt for Q22.** We have now seen the eval questions, so a change made to fix one of them would raise the score without showing that `/ask` works better on new questions.

**Limitation.** This is one run of 40 questions. The LLM may choose differently next time.
