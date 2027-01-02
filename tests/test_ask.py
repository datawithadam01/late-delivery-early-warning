"""Tests for /ask. A fake LLM is used, so no API key or internet is needed."""
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from src import ask as a
from src.api import app
from src.features import DB_PATH
from src.sql_guard import GuardError

pytestmark = pytest.mark.skipif(not DB_PATH.exists(), reason="run python src/ingest.py first")
client = TestClient(app)


def fake_llm(template, args, leftover=""):
    """An LLM that always sends the same reply."""
    reply = json.dumps({"template": template, "args": args, "leftover": leftover})
    return lambda prompt, question: reply


def test_answers_with_the_chosen_template():
    answer = a.ask("q", llm=fake_llm("late_rate_for", {"column": "market", "value": "Europe"}))
    assert answer["answered"] is True
    assert answer["columns"] == ["items", "late_rate"]
    assert answer["rows"] == [[48090, 0.577]]


def test_leftover_is_refused():
    llm = fake_llm("late_rate_for", {"column": "market", "value": "Europe"}, leftover="Standard Class")
    assert a.ask("q", llm=llm)["message"] == a.REFUSAL


@pytest.mark.parametrize("reply", [
    "not json",
    "[]",
    '{"template": "none", "args": {}, "leftover": ""}',
    '{"template": "late_rate_by", "args": {"column": "market"}}',
    '{"template": "late_rate_by", "args": {"column": "customer_email"}, "leftover": ""}',
    '{"template": "late_rate_by", "args": {"column": "market", "db_path": "x"}, "leftover": ""}',
    '{"template": "late_rate_range", "args": {"start": 1, "end": 2}, "leftover": ""}',
])
def test_bad_replies_are_refused(reply):
    assert a.ask("q", llm=lambda prompt, question: reply)["message"] == a.REFUSAL


@pytest.mark.parametrize("template, args", [
    ("late_rate_for", {"column": "market", "value": "Mars"}),    # gives (0, None)
    ("monthly_trend", {"year": 1999}),                           # gives no rows
])
def test_no_data(template, args):
    answer = a.ask("q", llm=fake_llm(template, args))
    assert answer["message"] == "No data found"
    assert answer["answered"] is False
    assert answer["rows"] == []


def test_prompt_has_real_values_and_no_eval_questions():
    prompt = a.build_prompt(DB_PATH)
    assert "Europe" in prompt and "Standard Class" in prompt
    questions = json.loads((a.ROOT / "tests" / "eval_questions.json").read_text(encoding="utf-8"))
    assert not [q["question"] for q in questions if q["question"].lower() in prompt.lower()]


def use_key(monkeypatch, key):
    """Set a fake key and stop the test from reading the real .env file."""
    monkeypatch.setattr(a, "load_dotenv", lambda path: None)
    if key is None:
        monkeypatch.delenv("LLM_API_KEY", raising=False)
    else:
        monkeypatch.setenv("LLM_API_KEY", key)


def test_missing_key_gives_a_clear_error(monkeypatch):
    use_key(monkeypatch, None)
    response = client.post("/ask", json={"question": "hello"})
    assert response.status_code == 503
    assert "LLM_API_KEY" in response.json()["detail"]


@pytest.mark.parametrize("outcome, status", [
    (httpx.ReadTimeout("slow"), 504),
    (httpx.ConnectError("offline"), 502),
    (httpx.Response(429), 429),
    (httpx.Response(404), 502),
    (httpx.Response(200, json={}), 502),
])
def test_llm_problems_give_clear_errors(monkeypatch, outcome, status):
    use_key(monkeypatch, "fake-key")

    def post(*args, **kwargs):
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(a.httpx, "post", post)
    assert client.post("/ask", json={"question": "hello"}).status_code == status


def blocked_query(*args, **kwargs):
    raise GuardError("query blocked or failed: interrupted")


def test_failed_template_query_gives_a_clear_error(monkeypatch):
    a.build_prompt(DB_PATH)                              # build the prompt before breaking queries
    monkeypatch.setattr(a.t, "run_query", blocked_query)
    monkeypatch.setattr(a, "call_llm", fake_llm("volume_by", {"column": "market"}))
    response = client.post("/ask", json={"question": "hello"})
    assert response.status_code == 503
    assert response.json()["detail"] == a.QUERY_FAILED


def test_failed_prompt_query_gives_a_clear_error(monkeypatch):
    a.build_prompt.cache_clear()                         # so the prompt is built again
    monkeypatch.setattr(a, "run_query", blocked_query)
    response = client.post("/ask", json={"question": "hello"})
    assert response.status_code == 503
    assert response.json()["detail"] == a.QUERY_FAILED


@pytest.mark.parametrize("question", ["","x" * (a.MAX_QUESTION_CHARS + 1)])
def test_question_length_is_limited(question):
    assert client.post("/ask", json={"question": question}).status_code == 422


def test_refusal_keeps_the_reason_but_the_api_does_not_send_it(monkeypatch):
    llm = fake_llm("volume_by", {"column": "market"}, leftover="in 2017")
    answer = a.ask("q", llm=llm)
    assert "in 2017" in answer["reason"]
    assert answer["choice"] == {"template": "volume_by", "arguments": {"column": "market"}}
    assert answer["template"] is None

    monkeypatch.setattr(a, "call_llm", llm)
    body = client.post("/ask", json={"question": "hello"}).json()
    assert "reason" not in body and "choice" not in body


@pytest.mark.parametrize("outcome, temporary", [
    (httpx.Response(429), True),
    (httpx.Response(503), True),
    (httpx.Response(404), False),
])
def test_only_temporary_errors_are_marked(monkeypatch, outcome, temporary):
    use_key(monkeypatch, "fake-key")
    monkeypatch.setattr(a.httpx, "post", lambda *args, **kwargs: outcome)
    with pytest.raises(a.AskError) as error:
        a.call_llm("prompt", "question")
    assert error.value.temporary is temporary
