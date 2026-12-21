"""Tests for the API. They need the database and the model:
run `python src/ingest.py` and then `python src/train.py` first."""
import pytest
from fastapi.testclient import TestClient

from src.api import app
from src.features import DB_PATH, LEAKAGE, MODEL_PATH

pytestmark = pytest.mark.skipif(
    not (DB_PATH.exists() and MODEL_PATH.exists()),
    reason="database or model missing: run python src/ingest.py and python src/train.py first")

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_risk_returns_ten_items_sorted_by_risk():
    response = client.get("/risk?top_n=10")
    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 10
    risks = [item["risk"] for item in items]
    assert risks == sorted(risks, reverse=True)           # highest risk first
    assert all(0 <= r <= 1 for r in risks)


def test_risk_summary_matches_items():
    body = client.get("/risk?top_n=10").json()
    summary, items = body["summary"], body["items"]
    assert summary["items_returned"] == len(items)
    assert summary["items_scored"] >= summary["items_returned"]
    assert summary["distinct_orders"] == len({item["order_id"] for item in items})
    assert summary["sales_value_of_flagged_items"] == pytest.approx(
        sum(item["sales"] for item in items), abs=0.05)


@pytest.mark.parametrize("query", ["top_n=0", "top_n=1001", "since=not-a-date"])
def test_risk_rejects_bad_input(query):
    assert client.get(f"/risk?{query}").status_code == 422


def test_risk_never_returns_leakage_columns():
    items = client.get("/risk?top_n=50").json()["items"]
    for item in items:
        assert not set(item) & set(LEAKAGE), f"leakage column in response: {set(item) & set(LEAKAGE)}"
        assert "is_late" not in item
