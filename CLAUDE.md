# Late-Delivery Early-Warning System

Predicts late deliveries (DataCo data in SQLite) and answers questions about the orders. Portfolio project; Adam must be able to explain every line.

## How to work with Adam
- Reply in simple English, short answers, one step at a time.
- Show a plan and wait for approval before changing files.
- After a change, explain it in plain words and say how to test it.
- You run the git commands. Before a commit or push, show the files and the message and wait for a yes. Add files by name, never `git add .`. Work on a branch, not on `main`.
- After each git command, say in one line what it did and why.
- Teach as you go: explain new ideas simply first, then ask Adam to say them back in his own words.
- Keep the "Current work" section below up to date as steps finish.

## Commands (PowerShell, from the repo folder, .venv active)
- `python src/ingest.py` builds `data/orders.db`
- `python src/train.py` builds `models/risk_model.joblib`
- `pytest` runs the tests
- `python tests/check_eval_questions.py` checks the 40 eval answers
- `uvicorn src.api:app --reload` starts the API
- `python src/run_eval.py` runs the 40 questions through `/ask` with the real LLM (uses quota, about 5 minutes) and saves `docs/eval_results.md`

## Rules
- Never read or commit `.env`. Never commit `docs/learning_notes.md` or scratch files in `notebooks/`.
- `src/features.py` is the only copy of the feature code.
- The demo is not live data: "this week" is 25-31 Jan 2018.
- Say "sales value of flagged items", never "revenue lost".
- Late-rate and volume queries use `WHERE is_cancelled = 0`. Rates 3 decimals, money and days 2.
- Some values have extra spaces, for example `'Health and Beauty '` and `'South of  USA '`.

## Current work: Step 5
1. (done) `src/sql_guard.py` with tests: one SELECT only, only `orders_view`, `LIMIT 200`, read-only connection, timeout.
2. (done) `src/templates.py` with tests: 10 fixed question templates (no free-text SQL): late_rate_by, late_count_by, top_n_late_by, late_sales_by, late_rate_for, worst_rate_by, monthly_trend, late_rate_range, avg_days_by, volume_by.
3. (done) `/ask` endpoint (`src/ask.py`): Gemini only picks a template; leftover or a bad reply means refusal. Tests use a fake LLM. Live check with the real key passed (2 Jan 2027).
4. (done, first run 29/40) `src/run_eval.py`: prints the pass rate on `tests/eval_questions.json`. Result rows must match exactly. The 5 `expect_refusal` questions must be refused.

Do not change the expected answers to make the eval pass.
