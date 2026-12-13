"""Verify the trained artifacts and API on a disposable copy. Run with dev dependencies."""
from contextlib import closing
from pathlib import Path
import secrets
import shutil
import sqlite3
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import app


def main():
    original = get_settings()
    with TemporaryDirectory() as folder:
        config = Settings("test", Path(folder), ())
        shutil.copytree(original.models_dir, config.models_dir, ignore=shutil.ignore_patterns("versions"))
        shutil.copytree(original.reports_dir, config.reports_dir)
        config.database_path.parent.mkdir()
        with closing(sqlite3.connect(original.database_path.as_uri() + "?mode=ro", uri=True)) as src:
            with closing(sqlite3.connect(config.database_path)) as dst:
                src.backup(dst)
        app.dependency_overrides[get_settings] = lambda: config
        try:
            client = TestClient(app)
            setup = dict(username="smoke", display_name="Smoke", password=secrets.token_hex(20))
            client.post("/api/auth/setup", json=setup).raise_for_status()
            def get(path):
                return client.get("/api/" + path).raise_for_status().json()

            assert get("health")["ready"]
            report = get("models")
            assert report["active_version"] == report["version"]
            for path in ("overview", "analytics", "cases", "transactions", "monitoring"):
                data = get(path)
                print(path, data.get("drift_rows", "ok"))
            tx = dict(merchant="Smoke", category=get("simulate/options")["categories"][0],
                      amount=58, hour=14, weekday=1, age_years=28, distance_km=5, city_pop=1000, gender="F")
            single = client.post("/api/predict", json=tx).raise_for_status().json()
            batch = client.post("/api/predict/batch", json={"items": [tx, tx]}).raise_for_status().json()
            assert all(x["score"] == single["score"] for x in batch["items"])
            detail = get(f"transactions/{single['transaction_id']}")
            assert detail["explanation"] == single["explanation"]
            print("Verified", report["version"])
        finally:
            app.dependency_overrides.clear()


if __name__ == "__main__":
    main()
