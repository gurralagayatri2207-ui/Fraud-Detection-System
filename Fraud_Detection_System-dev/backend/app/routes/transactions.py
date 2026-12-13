"""FR-07: live feed of processed transactions with filters."""

from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query

import pandas as pd
from app.db import raw_features
from app.services import Db, Model

router = APIRouter(tags=["transactions"])

FEED_STATUS = """CASE WHEN c.disposition = 'fraud' THEN 'confirmed_fraud'
                      WHEN c.disposition = 'legitimate' THEN 'legitimate'
                      ELSE t.status END"""
FEED_COLUMNS = f"""t.id, t.trans_num, t.event_time, t.processed_at, t.merchant, t.category, t.amount, t.state,
                   t.score, t.risk_level, t.source, t.latency_ms, c.id AS case_id, {FEED_STATUS} AS status"""

Risk = Literal["low", "medium", "elevated", "high"]
Status = Literal["cleared", "flagged", "confirmed_fraud", "legitimate"]


@router.get("/predictions")
@router.get("/transactions")
def transactions(
    db: Db,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    risk: Annotated[list[Risk] | None, Query()] = None,
    status: Annotated[Status | None, Query()] = None,
    source: Annotated[Literal["replay", "simulated", "api"] | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=60)] = None,
    min_amount: Annotated[float | None, Query(ge=0)] = None,
) -> dict:
    where, params = ["t.processed_at IS NOT NULL"], []
    if risk:
        where.append(f"t.risk_level IN ({', '.join('?' * len(risk))})")
        params += risk
    if status:
        where.append(f"{FEED_STATUS} = ?")
        params.append(status)
    if source:
        where.append("t.source = ?")
        params.append(source)
    if q:
        where.append("(t.merchant LIKE ? OR t.trans_num LIKE ? OR t.category LIKE ?)")
        params += [f"%{q}%", f"{q}%", f"%{q}%"]
    if min_amount is not None:
        where.append("t.amount >= ?")
        params.append(min_amount)
    rows = db.execute(
        f"""SELECT {FEED_COLUMNS} FROM transactions t LEFT JOIN cases c ON c.transaction_id = t.id
            WHERE {' AND '.join(where)} ORDER BY t.processed_at DESC, t.id DESC LIMIT ? OFFSET ?""",
        (*params, limit, offset),
    ).fetchall()
    return {"items": [dict(row) for row in rows]}


@router.get("/transactions/{transaction_id}")
def transaction(transaction_id: int, db: Db, model: Model) -> dict:
    row = db.execute(
        f"""SELECT {FEED_COLUMNS}, t.weekday, t.age_years, t.city_pop, t.gender, t.card_prior_count, t.amt_sum_24h,
                   t.card_key, t.hour, t.distance_km, t.secs_since_last, t.card_mean_amt,
                   t.count_24h, t.model_version, t.threshold
            FROM transactions t LEFT JOIN cases c ON c.transaction_id = t.id WHERE t.id = ? AND t.processed_at IS NOT NULL""",
        (transaction_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Transaction not found.")
    result = dict(row)
    result["explanation"] = (model.explain(pd.DataFrame([raw_features(row)]))
                             if model and model.version == row["model_version"] else None)
    for key in ("weekday", "age_years", "city_pop", "gender", "card_prior_count", "amt_sum_24h"):
        result.pop(key)
    return result
