# Eval results

- Model: gemini-3.5-flash-lite
- Date: 2027-01-02
- **Pass rate: 29/40 (72.5%)**

| Group | pass | wrong answer | refused | no data | error | pass rate |
|---|---|---|---|---|---|---|
| template | 24 | 0 | 1 | 0 | 0 | 24/25 (96.0%) |
| free | 0 | 0 | 10 | 0 | 0 | 0/10 (0.0%) |
| refusal | 5 | 0 | 0 | 0 | 0 | 5/5 (100.0%) |

## Wrong answers: 0

## Refused (should have answered): 11

| id | question | template | arguments | reason |
|---|---|---|---|---|
| 22 | What was the late rate in January 2018? | monthly_trend | {"year": 2018} | leftover: 'January' |
| 26 | What is the late rate for Standard Class orders in the Europe market? | late_rate_for | {"column": "ship_mode", "value": "Standard Class"} | leftover: 'in the Europe market' |
| 27 | How many Second Class items were late in 2017? | late_count_by | {"column": "ship_mode"} | leftover: 'Second Class items in 2017' |
| 28 | What share of non-cancelled sales value comes from late items? | none | {} | no template fits (leftover: 'What share of non-cancelled sales value comes from late items?') |
| 29 | What share of all late items are Standard Class? | late_count_by | {"column": "ship_mode"} | leftover: 'share of all late items for Standard Class' |
| 30 | What percentage of all order items were cancelled? | none | {} | no template fits (leftover: 'What percentage of all order items were cancelled?') |
| 31 | Which ship mode has the highest late rate in the Africa market? | worst_rate_by | {"column": "ship_mode", "n": 1} | leftover: 'in the Africa market' |
| 32 | What is the late rate for orders placed on weekends? | none | {} | no template fits (leftover: 'What is the late rate for orders placed on weekends?') |
| 33 | What is the late rate for Same Day orders placed before noon, and from noon onwards? | late_rate_for | {"column": "ship_mode", "value": "Same Day"} | leftover: 'placed before noon, and from noon onwards' |
| 34 | How many distinct orders have at least one late item? | none | {} | no template fits (leftover: 'How many distinct orders have at least one late item?') |
| 35 | By how many days on average are late items late? | none | {} | no template fits (leftover: 'By how many days on average are late items late?') |

## No data found: 0

## Errors (provider or database): 0
