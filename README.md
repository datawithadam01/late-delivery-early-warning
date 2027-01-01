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
To be written after the ask feature is built. The 40 test questions are in `tests/eval_questions.json`.

## Limitations
To be written: a short summary of the limits in the evaluation report.

## Decisions
See [DECISIONS.md](DECISIONS.md).
