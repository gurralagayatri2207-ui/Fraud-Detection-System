# FraudShield

**Explainable transaction fraud detection and investigation platform**

[![CI](https://github.com/gurralagayatri2207-ui/Fraud-Detection-System/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/gurralagayatri2207-ui/Fraud-Detection-System/actions/workflows/ci.yml) ![Python](https://img.shields.io/badge/Python-3.12-3776AB) ![LightGBM](https://img.shields.io/badge/ML-LightGBM-339933) ![FastAPI](https://img.shields.io/badge/FastAPI-009688) ![React](https://img.shields.io/badge/React-61DAFB) ![Docker](https://img.shields.io/badge/Docker-2496ED)

FraudShield combines transaction scoring, model evaluation, explainability and analyst workflows in a locally runnable machine learning application. It uses simulated financial transactions to demonstrate risk-based review rather than automatic payment blocking.

[Results](#model-performance) · [Features](#features) · [Architecture](#system-architecture) · [Quick start](#quick-start) · [Testing](#testing-and-verification) · [Roadmap](#roadmap)

## Application Demo

The sampled replay shows hourly transaction volumes and alerts. Nine of the first 2,255 transactions opened cases for review.

![FraudShield replay overview](docs/screenshots/overview.png)

<details>
<summary>Live feed and transaction inspection</summary>

Select a transaction to see its score, source and prediction reasons alongside the feed.

![Live feed and transaction inspection](docs/screenshots/transaction-feed.png)

</details>

<details>
<summary>Case investigation and SHAP contributions</summary>

The case view shows which features raised or lowered the score, alongside card history and analyst notes.

![Case investigation and SHAP contributions](docs/screenshots/case-investigation.png)

</details>

<details>
<summary>Held-out model performance</summary>

The active model report breaks down precision, recall and errors at the selected threshold.

![Held-out model performance](docs/screenshots/model-performance.png)

</details>

<details>
<summary>Model comparison on the validation partition</summary>

Eight candidates are compared at their own thresholds. Compact LightGBM was selected for held-out testing.

![Model comparison on the validation partition](docs/screenshots/validation-comparison.png)

</details>

<details>
<summary>Drift monitoring</summary>

Population Stability Index values compare the latest replay window with the validation sample.

![Drift monitoring](docs/screenshots/drift-monitoring.png)

</details>

<details>
<summary>Replay controls and manual scoring</summary>

Pause the stream and score a simulated purchase to inspect its risk level and leading factors.

![Replay controls and manual scoring](docs/screenshots/replay-simulator.png)

</details>

## Model performance

| Metric | Measured result |
| --- | ---: |
| Source records validated | 1,852,394 |
| Records in evaluated sample | 155,899 |
| Held-out test records | 46,851 |
| Test ROC-AUC | 0.998717 |
| Test average precision (PR-AUC) | 0.902745 |
| Precision at selected threshold | 65.18% |
| Recall at selected threshold | 89.02% |
| F1 at selected threshold | 75.26% |

The December 13, 2026 experiment used a deterministic card-hash subset of the simulated Sparkov dataset, chronological partitions and a validation-selected cost threshold. These are sample results, not full-population or live financial performance.

| Validation candidate | Average precision |
| --- | ---: |
| Compact LightGBM (selected) | 0.9477 |
| Weighted LightGBM | 0.9395 |
| LightGBM | 0.9392 |
| Weighted random forest | 0.9008 |
| Weighted decision tree | 0.6249 |
| Weighted logistic regression | 0.3432 |
| Isolation forest | 0.2153 |
| Prior baseline | 0.0038 |

Full methodology, confusion counts, limitations and error analysis: [evaluation report](Fraud_Detection_System-dev/docs/evaluation.md).

## Features

| Capability | Implementation |
| --- | --- |
| Fraud scoring | LightGBM, single and batch prediction APIs |
| Feature engineering | Transaction history, time, amount and merchant features |
| Explainability | Grouped TreeSHAP contributions and investigation reasons |
| Analyst workflow | Risk filters, cases, notes and review decisions |
| Transaction replay | Configurable local replay and manual scoring |
| Monitoring | Population Stability Index, model versions and latency |
| Access control | Administrator, analyst and viewer roles |

## System architecture

```mermaid
flowchart LR
    DATA[Simulated transaction dataset] --> VALID[Validation]
    VALID --> FEAT[Chronological feature engineering]
    FEAT --> TRAIN[Model comparison and training]
    TRAIN --> MODEL[Versioned LightGBM artifacts]
    REPLAY[Replay / API inputs] --> API[FastAPI scoring]
    MODEL --> API
    API --> EXPLAIN[TreeSHAP explanations]
    API --> DB[(SQLite)]
    DB --> UI[React analyst dashboard]
    EXPLAIN --> UI
    DB --> MON[PSI and operational monitoring]
    MON --> UI
```

## Technology stack

| Layer | Technologies |
| --- | --- |
| Machine learning | Python 3.12, LightGBM, scikit-learn, pandas, SHAP |
| Backend | FastAPI, SQLite |
| Frontend | React, TypeScript, Vite |
| Delivery | uv, npm, Docker Compose, Nginx, GitHub Actions |
| Testing | pytest, frontend tests and container builds |

## Engineering highlights

- Train-only feature fitting and chronological evaluation to reduce leakage.
- Validation-selected thresholds with explicit alert and missed-fraud costs.
- Version-aware explanations and drift monitoring with missing-value bins.
- Authenticated prediction and case APIs, with analyst decisions separate from model scores.
- Reproducible locked dependencies and offline versioned model artifacts.

## Quick start

Install uv and Node 24. Download the original [simulated fraud dataset](https://www.kaggle.com/datasets/kartik2112/fraud-detection). From the repository root, follow the expanded setup guide below to validate the ZIP and build the model and replay database.

Once the data and model are prepared, start the API and frontend in separate terminals:

```sh
cd Fraud_Detection_System-dev/backend
uv run --locked python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```sh
cd Fraud_Detection_System-dev/frontend
npm ci
npm run dev
```

Open [dashboard](http://localhost:5173) and create the first local administrator. API schema: [Swagger UI](http://localhost:8000/docs).

## Repository structure

```text
Fraud-Detection-System/
├── Fraud_Detection_System-dev/
│   ├── backend/     # API, ML, scripts and tests
│   ├── frontend/    # React analyst application
│   ├── docs/        # Evaluation, architecture and decisions
│   └── infrastructure/
├── .github/workflows/
├── Dockerfile
└── Docker Compose configuration
```

## Testing and verification

Backend pytest, frontend tests/build and container builds run through [GitHub Actions](https://github.com/gurralagayatri2207-ui/Fraud-Detection-System/actions). Model smoke tests require prepared local artifacts; CI does not download the full dataset.

## Roadmap

- [x] Local scoring, replay, explainability, monitoring and case workflows
- [x] Chronological model evaluation on the documented sample
- [ ] Full-population training and future-window/new-card evaluation
- [ ] Calibration, fairness review and distributed load testing
- [ ] Kafka/Redis integration, external experiment tracking and production deployment

The current implementation uses a single API worker and SQLite; Kafka, Redis and MLflow server are not integrated.

## Documentation

[Application guide](Fraud_Detection_System-dev/README.md) · [Architecture](Fraud_Detection_System-dev/docs/architecture.md) · [Evaluation](Fraud_Detection_System-dev/docs/evaluation.md) · [Roadmap](Fraud_Detection_System-dev/docs/roadmap.md)

## Detailed setup and API reference

<details>
<summary>Expand original installation, dataset preparation, Docker and API operations guide</summary>

Local fraud scoring and investigation with Python 3.12, LightGBM, FastAPI, SQLite and React. The [audit and measured results](Fraud_Detection_System-dev/docs/evaluation.md) describe the December 2026 sample run. The [application guide](Fraud_Detection_System-dev/README.md) covers analyst workflows, accounts and project structure.

## Start locally

Install uv and Node 24. Use the [original Kaggle ZIP](https://www.kaggle.com/datasets/kartik2112/fraud-detection) containing fraudTrain.csv and fraudTest.csv. Both contain simulated transactions. The ZIP, prepared data, accounts and model artifacts stay out of Git.

From this repository root, run the following once in PowerShell. If the workspace already contains a trained model and replay database, skip to starting the API.

```powershell
Set-Location Fraud_Detection_System-dev/backend
uv sync --locked
curl.exe -fL https://www.kaggle.com/api/v1/datasets/download/kartik2112/fraud-detection -o data/raw/fraud-detection.zip
uv run --locked python -m ml.preprocessing.validate_dataset data/raw/fraud-detection.zip | Out-File -Encoding utf8 data/reports/validation.json
if ($LASTEXITCODE -ne 0) { throw "Archive validation failed" }
uv run --locked python -m scripts.build_all --card-modulus 10
uv run --locked python -m scripts.smoke
```

On Linux use curl and redirect validator stdout with `> data/reports/validation.json`. Stop on a failed check. If a network proxy uses the system trust store, use `uv sync --locked --system-certs`.

Omit `--card-modulus 10` for all cards. The sample keeps one deterministic card hash bucket across both files, including all transactions of those cards. Training, feature extraction and evaluation use the same scope. Run builds offline. Back up the entire data directory first. A second build requires explicit `--replace` and discards **all** transactions, API history, cases and notes. Accounts live in a separate database. To keep an older database and enable API submissions, stop the API, back up the database and run `uv run --locked python -m scripts.upgrade_database` in backend.

Start each terminal at the repository root.

```sh
cd Fraud_Detection_System-dev/backend
uv run --locked python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```sh
cd Fraud_Detection_System-dev/frontend
npm ci
npm run dev
```

Open [the dashboard](http://localhost:5173) and create the first administrator locally. The Vite proxy forwards /api. Use one API worker because it owns the replay loop. The replay starts at five rows per second after warm-up. Pause it from Replay & Simulator. A replay reset preserves API transactions and their cases.

## Docker Compose

Copy `.env.example` to `.env` for optional Compose overrides. Native Python reads process variables listed in [backend/.env.example](Fraud_Detection_System-dev/backend/.env.example). A custom FRAUDSHIELD_DATA_DIR applies to native training and serving. Compose binds the application's backend/data directory. Stop native servers before switching to Docker.

```sh
docker compose build
# Only on a fresh data directory with the validated archive in place
docker compose run --rm api python -m scripts.build_all --card-modulus 10
docker compose up -d
docker compose logs api
docker compose down
```

Nginx serves React at localhost:5173 and proxies the API. Both host ports bind to loopback. On networks with private certificate authorities, the Dockerfile accepts an optional BuildKit secret named ca_bundle containing trusted public roots in PEM format. Use `docker build --secret id=ca_bundle,src=roots.pem --target api -t fraud_detection_system-api .` and repeat for web with the web tag. Start with `docker compose up --no-build`.

## Prediction contract

Use [Swagger UI](http://localhost:8000/docs) for schema details. Sign in through POST /api/auth/login with username and password and retain the HttpOnly session cookie. Viewers can read dashboards. Analysts and admins can score, investigate and control replay. Only admins manage users or reset replay. For HTTPS set FRAUDSHIELD_COOKIE_SECURE=true.

Example analyst request body for POST /api/predict

```json
{"merchant":"Example shop","category":"shopping_net","amount":125.50,"hour":22,"weekday":2,"age_years":35,"distance_km":15,"city_pop":40000,"gender":"F"}
```

Use GET /api/simulate/options for valid categories. Weekdays start at Monday zero. Amounts are USD. Omit history for a new card. For prior history include card_prior_count, secs_since_last, card_mean_amt, count_24h and amt_sum_24h. Calculate them before the event, excluding timestamp peers. Caller-supplied history is trusted. The API records receipt time in UTC and accepts the event hour and weekday separately. Never send a card number.

| Route under /api | Behavior |
| --- | --- |
| POST /predict | Returns transaction ID, model version, score, risk, threshold, flag, latency, case ID and grouped TreeSHAP contributions with reasons |
| POST /predict/batch | Wrap 1–100 objects in an `items` array. One SQLite transaction, input order preserved. Retrying creates new records |
| GET /predictions or /transactions | Filter by source, risk, status, q and min_amount. Page using limit and offset. GET /transactions/{id} explains processed rows when the scoring version is active |
| GET /overview and /monitoring | Select source=api or source=replay. Overview spans recorded versions. PSI and reviewed precision use the active version |
| GET /models | Validation leaderboard, test operating points, error cohorts, confusion matrix, curves, global SHAP and inference timing |
| GET /health | Authenticated API liveness plus model/database readiness and individual dependency states |

Missing sessions return 401, insufficient roles 403, missing rows 404, invalid input 422 and unavailable scoring dependencies 503. Simulations use a separate source. Analyst decisions never overwrite predictions. A high score is a review signal. No calibration or automatic payment blocking is assumed.

## Tests and operations

Run `uv run --locked python -m pytest -q` in backend and `npm test` plus `npm run build` in frontend. CI runs these checks and container builds without downloading the dataset. The optional smoke command above exercises the trained model and an isolated copy of the local database.

Model artifacts and their preprocessing specification live under backend/data/models. Each run snapshots the booster, metadata, drift bins and report under versions/{version}. Reports and runs.json provide local experiment tracking. To restore a compatible snapshot offline, back up data, copy its three model files into models and its model_report.json into reports. Use matching analytics and replay data from the same build. Restart and run the smoke check. Model loading checks the saved checksum and feature layout for new artifacts.

PSI compares validation deciles with up to 5,000 recent scores per source after 200 observations. Missing values have a separate bin. A PSI of 0.10 warrants review and 0.25 warrants investigation. Check upstream schema and population changes, then compare later labeled outcomes before retraining. Reviewed-case precision is subject to selection bias. No production service or automated retraining is configured.

</details>
