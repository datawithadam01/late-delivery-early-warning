"""Run every SQL in eval_questions.json and compare it with the expected answer.

Run from the repo folder:  python tests/check_eval_questions.py
"""
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS_PATH = ROOT / "tests" / "eval_questions.json"
DB_PATH = ROOT / "data" / "orders.db"


def main():
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    problems = []

    # No two questions may share an id, a wording or a SQL query.
    for key in ["id", "question", "sql"]:
        values = [q[key] for q in questions if q[key] is not None]
        if len(values) != len(set(values)):
            problems.append(f"duplicate {key}")

    # mode=ro opens the database read-only, so no query can change the data.
    con = sqlite3.connect(f"{DB_PATH.as_uri()}?mode=ro", uri=True)
    checked = 0
    for q in questions:
        if q.get("expect_refusal"):      # refusal tests have no SQL to run
            continue
        rows = [list(row) for row in con.execute(q["sql"])]
        checked += 1
        if rows != q["expected"]:
            problems.append(f"question {q['id']}: expected {q['expected']}, got {rows}")
    con.close()

    refusals = len(questions) - checked
    print(f"{len(questions)} questions: {checked} SQL checked, {refusals} refusal tests")
    if problems:
        print("\n".join(problems))
        sys.exit(1)
    print("All passed")


if __name__ == "__main__":
    main()
