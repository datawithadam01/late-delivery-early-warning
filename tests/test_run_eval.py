"""Tests for the eval runner. Answers are fake, so there are no LLM calls and no waiting."""
import pytest

from src import run_eval as e
from src.ask import NO_DATA, REFUSAL, AskError, MissingKeyError, result

NORMAL = {"id": 1, "question": "a", "type": "volume_by", "expected": [["x", 1]]}
REFUSE = {"id": 2, "question": "b", "type": "refusal", "expected": None, "expect_refusal": True}


def answered(rows):
    return result("OK", "volume_by", {"column": "market"}, rows=rows)


@pytest.mark.parametrize("question, answer, outcome", [
    (NORMAL, answered([["x", 1]]), "pass"),
    (NORMAL, answered([["x", 2]]), "wrong answer"),
    (NORMAL, result(REFUSAL), "refused"),
    (NORMAL, result(NO_DATA), "no data"),
    (REFUSE, result(REFUSAL), "pass"),
    (REFUSE, result(NO_DATA), "no data"),
    (REFUSE, answered([["x", 1]]), "wrong answer"),
])
def test_grade(question, answer, outcome):
    assert e.grade(question, answer) == outcome


def fake_ask(*replies):
    """Each call gives the next reply. An exception is raised, anything else is returned."""
    remaining = list(replies)

    def ask_function(text):
        reply = remaining.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    return ask_function


def busy():
    return AskError(502, "busy", temporary=True)


def test_temporary_error_is_retried_with_longer_waits():
    waits = []
    records = e.run([NORMAL], fake_ask(busy(), busy(), answered([["x", 1]])), waits.append)
    assert records[0]["outcome"] == "pass"
    assert waits == [10, 20]


def test_gives_up_after_three_retries():
    waits = []
    records = e.run([NORMAL], fake_ask(busy(), busy(), busy(), busy()), waits.append)
    assert records[0]["outcome"] == "error"
    assert waits == [10, 20, 40]


def test_wrong_answer_and_permanent_error_are_not_retried():
    waits = []
    ask_function = fake_ask(answered([["x", 2]]), AskError(502, "status 404"))
    records = e.run([NORMAL, REFUSE], ask_function, waits.append)
    assert [r["outcome"] for r in records] == ["wrong answer", "error"]
    assert waits == [e.SECONDS_BETWEEN_CALLS]    # only the normal pause, no retry


@pytest.mark.parametrize("error", [MissingKeyError(503, "no key"), AskError(502, "status 400")])
def test_run_stops_at_once_if_no_question_can_work(error):
    with pytest.raises(AskError):
        e.run([NORMAL, REFUSE], fake_ask(error), lambda seconds: None)


def test_report_has_totals_groups_and_failures():
    records = e.run([NORMAL, REFUSE], fake_ask(answered([["x", 1]]), busy(), busy(), busy(), busy()),
                    lambda seconds: None)
    text = e.report(records, "2027-01-02")
    assert "Pass rate: 1/2 (50.0%)" in text
    assert "INCOMPLETE RUN" in text
    assert "| template | 1 |" in text
    assert "| 2 | b |" in text
    assert e.MODEL_NAME in text and "2027-01-02" in text
