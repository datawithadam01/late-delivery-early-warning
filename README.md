# Late-Delivery Early-Warning System
Predicts which orders will be late before they ship, and shows the orders and the sales value of flagged items.
Status: in development.

## What it does
To be written: the problem, who it helps and the main features.

## Demo (not live data)
The dataset has no open orders. The `/risk` endpoint therefore treats the last 7 days of data (25-31 Jan 2018) as "this week's orders". This is a demo, not live data.

## Architecture
![Architecture](docs/architecture.png)

Dashed boxes are planned and not built yet.

## How to run
To be written: setup steps from a fresh clone.

### Run the tests
The database and the model are not committed to git, so build them first:

```
python src/ingest.py
python src/train.py
pytest
```

## How it was evaluated
Model results and limits are in [docs/EVALUATION.md](docs/EVALUATION.md).

## The ask feature and its pass rate
`POST /ask` answers questions about the orders. Google's Gemini model (`gemini-3.5-flash-lite`) only chooses one of 10 fixed query templates and fills in values such as the market. It never writes SQL. The code checks the choice and runs the query through a read-only SQL guard. If part of the question is not covered, the question is refused.

First result on 40 test questions (2 Jan 2027): **29/40 (72.5%), with 0 wrong answers.**

| Group | Passed |
|---|---|
| Questions that fit a template | 24/25 |
| Harder questions (for example, with two filters) | 0/10, all refused |
| Questions that must be refused | 5/5 |

Details are in [docs/eval_results.md](docs/eval_results.md).

**Limitation.** The model can miss part of a question and answer an easier one. The response shows the template and values used, so you can check.

**Data sent to Google.** Your question and the values of the columns you can ask about (such as market and country names) are sent to Google's Gemini free tier, which may use them to improve its products. Order rows are not sent. Do not type private information in a question.

## Limitations
To be written: a short summary of the limits in the evaluation report.

## Decisions
See [DECISIONS.md](DECISIONS.md).
