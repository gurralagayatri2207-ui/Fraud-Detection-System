import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

import lightgbm as lgb
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.db import init_schema
from app.main import app
from ml.features.engineering import feature_names
from ml.inference.scorer import Scorer

TX = dict(merchant="Market", category="food", amount=50, hour=11, weekday=3,
          age_years=38, distance_km=7, city_pop=10000, gender="F")


@pytest.fixture
def system():
    with TemporaryDirectory() as folder:
        config = Settings("test", Path(folder), ())
        init_schema(config.database_path)
        spec = {"categories": ["food"], "category_freq": {"food": 1.0}}
        config.models_dir.mkdir()
        x = np.zeros((100, len(feature_names(spec))))
        x[:, 0] = np.log1p(np.arange(100))
        booster = lgb.train({"objective": "binary", "num_threads": 1, "verbose": -1},
                            lgb.Dataset(x, label=(x[:, 0] > 3).astype(int)), num_boost_round=5)
        booster.save_model(str(config.models_dir / "model.txt"))
        meta = dict(version="test", spec=spec, threshold=0.8, high_risk_score=0.9, medium_score=0.4)
        (config.models_dir / "model.json").write_text(json.dumps(meta))
        app.dependency_overrides[get_settings] = lambda: config
        try:
            client = TestClient(app)
            assert client.post("/api/predict", json=TX).status_code == 401
            credentials = dict(username="testadmin", password="Pass-Example-123")
            assert client.post("/api/auth/setup", json=dict(**credentials, display_name="Test")).is_success
            yield client, config
        finally:
            app.dependency_overrides.clear()


def test_batch_history_explanations_and_reset(system):
    client, config = system
    response = client.post("/api/predict/batch", json={"items": [TX, dict(TX, amount=1)]})
    assert response.status_code == 200, response.text
    high, low = response.json()["items"]
    assert high["case_id"] and not low["flagged"]
    assert client.post("/api/predict", json=TX).json()["score"] == high["score"]
    explanation = high["explanation"]
    logit = explanation["base_value"] + sum(x["contribution"] for x in explanation["contributions"])
    assert 1 / (1 + math.exp(-logit)) == pytest.approx(high["score"], abs=1e-5)
    assert explanation["reasons"]
    assert client.post("/api/replay", json={"action": "reset"}).is_success
    history = client.get("/api/predictions?source=api&offset=1").json()["items"]
    assert len(history) == 2
    assert client.get(f"/api/transactions/{high['transaction_id']}").json()["explanation"] == explanation
    assert client.get("/api/overview?source=api").json()["processed"]["count"] == 3
    assert client.get("/api/overview").json()["processed"]["count"] == 0
    assert client.get("/api/monitoring?source=api").json()["drift_rows"] == 3
    assert client.get("/api/monitoring").json()["drift_rows"] == 0
    assert client.get("/api/models").status_code == 404
    assert client.get("/api/health").json()["ready"]
    assert Scorer(config.models_dir).version == high["model_version"]


def test_validation_and_permission(system):
    client, _ = system
    for bad in [dict(amount=-1), dict(category="unknown"), dict(count_24h=1), dict(is_fraud=1),
                dict(card_prior_count=1), dict(hour=24), dict(amount=True)]:
        assert client.post("/api/predict/batch", json={"items": [TX, dict(TX, **bad)]}).status_code == 422
    for batch in [[], [TX] * 101]:
        assert client.post("/api/predict/batch", json={"items": batch}).status_code == 422
    assert client.get("/api/predictions").json()["items"] == []
    credentials = dict(username="readuser", password="Pass-Example-123")
    assert client.post("/api/users", json=dict(**credentials, display_name="Read", role="viewer")).is_success
    assert client.post("/api/auth/login", json=credentials).is_success
    assert client.post("/api/predict", json=TX).status_code == 403
    assert client.get("/api/predictions").is_success
