"""Runs the 40 eval questions through ask() and saves the pass rate.

Run: python src/run_eval.py
It uses the real LLM, so it needs the key in .env and uses quota.
"""
import json
import sys
import time
from datetime import date
from pathlib import Path

# So that "python src/run_eval.py" can import the src package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.ask import MODEL_NAME, NO_DATA, REFUSAL, AskError, MissingKeyError, ask
from src.features import ROOT

QUESTIONS_PATH = ROOT / "tests" / "eval_questions.json"
RESULTS_PATH = ROOT / "docs" / "eval_results.md"
SECONDS_BETWEEN_CALLS = 5              # the limit is 15 calls a minute
RETRY_WAITS = (10, 20, 40)             # seconds, only for temporary provider errors
OUTCOMES = ("pass", "wrong answer", "refused", "no data", "error")
GROUPS = ("template", "free", "refusal")


def group_of(question):
    return question["type"] if question["type"] in ("free", "refusal") else "template"


def ask_with_retries(text, ask_function, sleep):
    """Return (answer, None), or (None, error) if the question could not be processed."""
    for wait in (*RETRY_WAITS, None):
        try:
            return ask_function(text), None
        except MissingKeyError:
            raise
        except AskError as error:
            if not error.temporary or wait is None:
                return None, error
            print(f"   {error} Retrying in {wait} seconds.", flush=True)
            sleep(wait)


def grade(question, answer):
    """Compare one answer with the expected one. Returns an outcome."""
    if question.get("expect_refusal"):
        if answer["message"] == REFUSAL:
            return "pass"
    elif answer["answered"] and answer["rows"] == question["expected"]:
        return "pass"
    if answer["message"] == REFUSAL:
        return "refused"
    if answer["message"] == NO_DATA:
        return "no data"
    return "wrong answer"


def run(questions, ask_function=ask, sleep=time.sleep):
    """Ask every question and return one record for each."""
    records = []
    for number, question in enumerate(questions, start=1):
        if number > 1:
            sleep(SECONDS_BETWEEN_CALLS)
        answer, error = ask_with_retries(question["question"], ask_function, sleep)
        # An error on the first question that will not fix itself would repeat 40 times.
        if error and not error.temporary and number == 1:
            raise error

        record = {"id": question["id"], "question": question["question"], "group": group_of(question)}
        if error:
            record.update(outcome="error", template=None, arguments={}, reason=str(error))
        else:
            record.update(outcome=grade(question, answer), reason=answer["reason"],
                          template=answer["choice"]["template"], arguments=answer["choice"]["arguments"])
            if record["outcome"] == "wrong answer":
                record["reason"] = ("answered a question it should refuse" if question.get("expect_refusal")
                                    else "the rows are different from the expected rows")
        records.append(record)
        print(f"{number}/{len(questions)} {record['outcome']}", flush=True)
    return records


def score(records):
    passed = sum(r["outcome"] == "pass" for r in records)
    return f"{passed}/{len(records)} ({100 * passed / len(records):.1f}%)" if records else "0/0"


def cell(value):
    """Make a value safe to put in a table cell."""
    return str(value).replace("|", "\\|").replace("\n", " ")


def report(records, run_date):
    """The results as Markdown text."""
    errors = [r for r in records if r["outcome"] == "error"]
    lines = ["# Eval results", "", f"- Model: {MODEL_NAME}", f"- Date: {run_date}",
             f"- **Pass rate: {score(records)}**"]
    if errors:
        lines.append(f"- **INCOMPLETE RUN: {len(errors)} question(s) got an error. "
                     "They do not count as a pass.**")

    lines += ["", "| Group | " + " | ".join(OUTCOMES) + " | pass rate |",
              "|---" * (len(OUTCOMES) + 2) + "|"]
    for group in GROUPS:
        members = [r for r in records if r["group"] == group]
        counts = [str(sum(r["outcome"] == o for r in members)) for o in OUTCOMES]
        lines.append(f"| {group} | " + " | ".join(counts) + f" | {score(members)} |")

    # Wrong answers first: they are worse than a refusal.
    sections = (("Wrong answers", "wrong answer"), ("Refused (should have answered)", "refused"),
                ("No data found", "no data"), ("Errors (provider or database)", "error"))
    for title, outcome in sections:
        failed = [r for r in records if r["outcome"] == outcome]
        lines += ["", f"## {title}: {len(failed)}"]
        if failed:
            lines += ["", "| id | question | template | arguments | reason |", "|---|---|---|---|---|"]
            lines += [f"| {r['id']} | {cell(r['question'])} | {cell(r['template'] or '-')} | "
                      f"{cell(json.dumps(r['arguments'], ensure_ascii=False))} | {cell(r['reason'])} |"
                      for r in failed]
    return "\n".join(lines) + "\n"


def main():
    # Some values have accents, which the Windows terminal may not be able to print.
    sys.stdout.reconfigure(errors="replace")
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    try:
        records = run(questions)
    except AskError as error:
        sys.exit(f"Stopped, nothing was saved: {error}")
    text = report(records, date.today().isoformat())
    RESULTS_PATH.write_text(text, encoding="utf-8")
    print(f"\n{text}\nSaved to {RESULTS_PATH}")


if __name__ == "__main__":
    main()
