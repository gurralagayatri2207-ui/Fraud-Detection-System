# FraudShield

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
