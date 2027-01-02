"""The templates must give the expected rows for eval questions 1-25."""
import json
from pathlib import Path

import pytest

from src import templates as t

QUESTIONS = json.loads((Path(__file__).parent / "eval_questions.json").read_text(encoding="utf-8"))
EXPECTED = {q["id"]: q["expected"] for q in QUESTIONS}

# question id -> (template, arguments)
CALLS = {
    1: (t.worst_rate_by, ("ship_mode", 1)),
    2: (t.top_n_late_by, ("market", 3)),
    3: (t.late_sales_by, ("market",)),
    4: (t.late_rate_for, ("market", "Europe")),
    5: (t.worst_rate_by, ("order_region", 3)),
    6: (t.late_rate_by, ("department_name",)),
    7: (t.monthly_trend, (2017,)),
    8: (t.late_rate_range, ("2017-07-01", "2017-10-01")),
    9: (t.avg_days_by, ("ship_mode",)),
    10: (t.volume_by, ("customer_segment",)),
    11: (t.late_rate_by, ("market",)),
    12: (t.late_count_by, ("ship_mode",)),
    13: (t.late_count_by, ("customer_segment",)),
    14: (t.late_count_by, ("payment_type",)),
    15: (t.top_n_late_by, ("category_name", 5)),
    16: (t.top_n_late_by, ("order_country", 5)),
    17: (t.late_sales_by, ("ship_mode",)),
    18: (t.late_rate_for, ("ship_mode", "Same Day")),
    19: (t.late_rate_for, ("department_name", "Golf")),
    20: (t.worst_rate_by, ("category_name", 5)),
    21: (t.monthly_trend, (2016,)),
    22: (t.late_rate_range, ("2018-01-01", "2018-02-01")),
    23: (t.avg_days_by, ("market",)),
    24: (t.volume_by, ("market",)),
    25: (t.volume_by, ("ship_mode",)),
}


@pytest.mark.parametrize("question_id", CALLS)
def test_template_matches_expected(question_id):
    template, args = CALLS[question_id]
    assert [list(row) for row in template(*args)] == EXPECTED[question_id]


def test_value_with_extra_spaces_is_found():
    assert t.late_rate_for("order_region", "south of usa")[0][0] == 3855


def test_value_is_never_run_as_sql():
    assert t.late_rate_for("market", "Europe' OR '1'='1") == [(0, None)]


@pytest.mark.parametrize(
    "template, args",
    [
        (t.late_rate_by, ("customer_email",)),
        (t.volume_by, ("market; DROP TABLE orders_clean",)),
        (t.top_n_late_by, ("market", 0)),
        (t.worst_rate_by, ("market", "3")),
        (t.late_rate_range, ("2017-13-01", "2017-10-01")),
    ],
)
def test_bad_input_is_refused(template, args):
    with pytest.raises(ValueError):
        template(*args)
