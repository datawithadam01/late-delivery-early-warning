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

**One honest line.** Ship mode alone gives most of the signal. Boosting adds 0.072 PR-AUC over it (95% bootstrap range 0.069 to 0.075), logistic regression adds 0.054. At the top 20% of the ranking, only boosting beats the baseline (P@20%: 0.984 against 0.954; logistic regression ties the baseline at 0.954).

**Segments.** Scores are about the same before and from Oct 2017 (boosting 0.857 and 0.859), even though the data changed. Ship mode, which carries most of the signal, did not shift.

**Limitations.**
- About 0.02 of boosting's score comes from order_hour (late rates step up by about 7 points from noon). A noon feature lifted logistic regression only to 0.842, so the effect is not fully explained and may be a quirk of this dataset.
- The best model was picked on the test set (two models, defaults only, no tuning). Tuning later needs a validation period inside train.
- The saved model learned only up to April 2017. Retrain on all data before deploying (Step 3).
- In real use, labels for orders just before the split date would not exist yet, because delivery takes days.
- Calibration looks good where bins are large; the PR-AUC gaps are bootstrapped over orders, but P@k gaps are not.