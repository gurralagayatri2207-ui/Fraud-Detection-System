"""FR-11: replay controls and manual (visibly simulated) transaction scoring."""

from secrets import token_hex
from typing import Literal

import pandas as pd
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.db import now, raw_features
from app.auth import AnalystUser
from app.services import Db, Model
from pipelines.consumers.scoring import process_pending, score_transaction

router = APIRouter(tags=["replay"])


class ReplayCommand(BaseModel):
    action: Literal["start", "pause", "step", "reset"]
    speed: int | None = Field(default=None, ge=1, le=100)
    step_size: int = Field(default=500, ge=1, le=5000)


class SimulatedTransaction(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True, strict=True)
    merchant: str = Field(default="Manual entry", min_length=1, max_length=60)
    category: str = Field(min_length=1, max_length=80)
    amount: float = Field(gt=0, le=50_000)
    hour: int = Field(ge=0, le=23)
    weekday: int = Field(ge=0, le=6)
    age_years: float = Field(ge=14, le=100)
    distance_km: float = Field(ge=0, le=20_000)
    city_pop: float = Field(ge=0, le=10_000_000)
    gender: Literal["F", "M"]
    secs_since_last: float | None = Field(default=None, ge=0)
    card_prior_count: int = Field(default=0, ge=0, le=1_000_000_000)
    card_mean_amt: float | None = Field(default=None, ge=0)
    count_24h: int = Field(default=0, ge=0)
    amt_sum_24h: float = Field(default=0, ge=0)


    @model_validator(mode="after")
    def consistent_history(self):
        known = self.card_prior_count > 0
        if known != (self.secs_since_last is not None) or known != (self.card_mean_amt is not None):
            raise ValueError("Provide time since last transaction and mean amount exactly when prior history exists")
        if self.count_24h > self.card_prior_count or (not self.count_24h and self.amt_sum_24h):
            raise ValueError("Inconsistent daily count or spend")
        if known and (self.secs_since_last <= 86400) != bool(self.count_24h):
            raise ValueError("Daily count must agree with time since last transaction")
        return self


class Batch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[SimulatedTransaction] = Field(min_length=1, max_length=100)


def _status(db) -> dict:
    state = db.execute("SELECT running, speed FROM replay_state WHERE id = 1").fetchone()
    counts = db.execute(
        """SELECT COUNT(*) AS total, COALESCE(SUM(processed_at IS NOT NULL), 0) AS processed,
                  MAX(CASE WHEN processed_at IS NOT NULL THEN event_time END) AS last_event_time
           FROM transactions WHERE source = 'replay'""").fetchone()
    return {"running": bool(state["running"]), "speed": state["speed"], "total": counts["total"],
            "processed": counts["processed"], "remaining": counts["total"] - counts["processed"],
            "last_event_time": counts["last_event_time"]}


@router.get("/replay")
def replay_status(db: Db) -> dict:
    return _status(db)


@router.post("/replay")
def replay_command(user: AnalystUser, command: ReplayCommand, db: Db, model: Model) -> dict:
    if command.action == "reset" and user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Resetting the replay requires the admin role.")
    if command.speed is not None:
        db.execute("UPDATE replay_state SET speed = ? WHERE id = 1", (command.speed,))
    if command.action in ("start", "pause"):
        db.execute("UPDATE replay_state SET running = ? WHERE id = 1", (int(command.action == "start"),))
    elif command.action == "step":
        if model is None:
            raise HTTPException(status_code=503, detail="No trained model.")
        process_pending(db, model, command.step_size)
    elif command.action == "reset":
        db.executescript(
            """BEGIN IMMEDIATE;
               CREATE TEMP TABLE reset_cases AS SELECT c.id FROM cases c JOIN transactions t
                   ON c.transaction_id = t.id WHERE t.source <> 'api';
               DELETE FROM audit_events WHERE case_id IN (SELECT id FROM reset_cases);
               DELETE FROM case_notes WHERE case_id IN (SELECT id FROM reset_cases);
               DELETE FROM cases WHERE id IN (SELECT id FROM reset_cases);
               DROP TABLE reset_cases;
               DELETE FROM transactions WHERE source = 'simulated';
               UPDATE transactions SET score = NULL, risk_level = NULL, status = NULL, processed_at = NULL,
                      latency_ms = NULL, model_version = NULL, threshold = NULL WHERE source = 'replay';
               UPDATE replay_state SET running = 0 WHERE id = 1;""")
    db.commit()
    return _status(db)


@router.get("/simulate/options")
def simulate_options(model: Model) -> dict:
    if model is None:
        raise HTTPException(status_code=503, detail="No trained model.")
    return {"categories": model.spec["categories"], "threshold": model.threshold,
            "high_risk_score": model.high_risk_score, "model_version": model.version}


@router.post("/simulate")
def simulate(user: AnalystUser, request: SimulatedTransaction, db: Db, model: Model) -> dict:
    return submit(user, [request], db, model, "simulated")[0]


@router.post("/predict")
def predict(user: AnalystUser, request: SimulatedTransaction, db: Db, model: Model) -> dict:
    return submit(user, [request], db, model, "api")[0]


@router.post("/predict/batch")
def batch(user: AnalystUser, request: Batch, db: Db, model: Model) -> dict:
    return {"items": submit(user, request.items, db, model, "api")}


def submit(user, requests, db, model, source):
    if model is None:
        raise HTTPException(status_code=503, detail="No trained model.")
    if any(item.category not in model.spec["categories"] for item in requests):
        raise HTTPException(status_code=422, detail="Unknown category.")
    if source == "api":
        schema = db.execute("SELECT sql FROM sqlite_master WHERE name='transactions'").fetchone()[0]
        if "'api'" not in schema:
            raise HTTPException(status_code=503, detail="Legacy database. Run python -m scripts.upgrade_database offline.")
    with db:
        return [_insert(item, user["username"], source, db, model) for item in requests]


def _insert(request, actor, source, db, model):
    values = request.model_dump()
    merchant = values.pop("merchant")
    cursor = db.execute(
        f"""INSERT INTO transactions (trans_num, event_time, merchant, category, amount, source,
               hour, weekday, age_years, distance_km, city_pop, gender, secs_since_last,
               card_prior_count, card_mean_amt, count_24h, amt_sum_24h)
            VALUES (?, ?, ?, ?, ?, ?, {', '.join('?' * 11)})""",
        (f"{source.upper()}-{token_hex(8)}", now()[:19].replace("T", " "), f"{merchant} (simulated by {actor})" if source == "simulated" else merchant,
         values["category"], values["amount"], source, values["hour"], values["weekday"], values["age_years"],
         values["distance_km"], values["city_pop"], values["gender"], values["secs_since_last"],
         values["card_prior_count"], values["card_mean_amt"], values["count_24h"], values["amt_sum_24h"]),
    )
    transaction_id = cursor.lastrowid
    row = db.execute("SELECT * FROM transactions WHERE id = ?", (transaction_id,)).fetchone()
    raw = raw_features(row)
    result = score_transaction(db, model, transaction_id, raw)
    return {"transaction_id": transaction_id, "source": source, "model_version": model.version, **result,
            "threshold": model.threshold, "explanation": model.explain(pd.DataFrame([raw]))}
