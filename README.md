# Late-Delivery Early-Warning System
Predicts which orders will be late before they ship, and shows the orders and revenue at risk.
Status: in development. Target: live by 31 Dec 2026.

## Demo data: not live

The dataset has no open orders. The `/risk` endpoint therefore treats the last 7 days of data (25-31 Jan 2018) as "this week's orders". This is a demo, not live data.

## Run the tests

The database and the model are not committed to git, so build them first:

```
python src/ingest.py
python src/train.py
pytest
```
