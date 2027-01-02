"""The API: /health, /risk and /ask.

/risk scores the demo week's orders with the saved model and returns the riskiest items.
/ask answers a question with one of the fixed templates (src/ask.py).
"""
from contextlib import asynccontextmanager
from datetime import date, datetime
from functools import lru_cache

import joblib
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from src.ask import MAX_QUESTION_CHARS, AskError, ask
# The feature code is shared with training (src/features.py). Never copy it here.
from src.features import DB_PATH, FEATURES, MODEL_PATH, load_data

# The dataset has no open orders, so the demo treats the last 7 days of data
# (25-31 Jan 2018) as "this week's orders". It is NOT live data.
DEMO_SINCE = date(2018, 1, 25)


@lru_cache(maxsize=1)
def get_model():
    """Load the saved model from disk once, then keep it in memory."""
    return joblib.load(MODEL_PATH)


@asynccontextmanager
async def lifespan(app):
    get_model()    # load at startup, so a missing model file fails right away
    yield


app = FastAPI(title="Late-Delivery Early-Warning System", lifespan=lifespan)


# --- What /risk sends back. Only these fields can leave the API, so is_late and
# --- the other leakage columns can never appear in a response.
class RiskItem(BaseModel):
    order_item_id: int
    order_id: int
    order_date: datetime
    ship_mode: str
    market: str
    sales: float
    risk: float          # chance the item is late, 0 to 1


class RiskSummary(BaseModel):
    since: date
    items_scored: int
    items_returned: int
    distinct_orders: int
    sales_value_of_flagged_items: float    # the sales value of the returned items, not money lost


class RiskResponse(BaseModel):
    summary: RiskSummary
    items: list[RiskItem]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/risk", response_model=RiskResponse)
def risk(
    top_n: int = Query(100, ge=1, le=1000, description="How many of the riskiest items to return"),
    since: date = Query(DEMO_SINCE, description="Score orders placed on or after this date (YYYY-MM-DD)"),
):
    """Score the orders placed since a date and return the riskiest items first."""
    df = load_data(DB_PATH, since=since)                      # same feature code as training
    if df.empty:
        return RiskResponse(
            summary=RiskSummary(since=since, items_scored=0, items_returned=0,
                                distinct_orders=0, sales_value_of_flagged_items=0.0),
            items=[])

    df["risk"] = get_model().predict_proba(df[FEATURES])[:, 1]    # column 1 = chance of late
    top = df.sort_values("risk", ascending=False, kind="mergesort").head(top_n)
    top = top.assign(risk=top["risk"].round(3), sales=top["sales"].round(2))

    columns = ["order_item_id", "order_id", "order_date", "ship_mode", "market", "sales", "risk"]
    return RiskResponse(
        summary=RiskSummary(
            since=since,
            items_scored=len(df),
            items_returned=len(top),
            distinct_orders=int(top["order_id"].nunique()),
            sales_value_of_flagged_items=round(float(top["sales"].sum()), 2)),
        items=top[columns].to_dict("records"))


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS)


class AskResponse(BaseModel):
    answered: bool
    message: str                  # "OK", "No data found" or why it was refused
    template: str | None          # which template ran, so you can see what was answered
    arguments: dict
    columns: list[str]
    rows: list[list]


@app.post("/ask", response_model=AskResponse)
def ask_question(request: AskRequest):
    """Answer a question about the orders."""
    try:
        return ask(request.question)
    except AskError as error:
        raise HTTPException(status_code=error.status, detail=str(error)) from error
