"""Shared request dependencies: database connections, the deployed model, and JSON reports."""

from collections.abc import Iterator
from contextlib import closing
import json
import logging
from threading import Lock
from lightgbm.basic import LightGBMError
from pathlib import Path
import sqlite3
from typing import Annotated

from fastapi import Depends, HTTPException

from app.config import Settings, get_settings
from app.db import connect
from ml.inference.scorer import Scorer

_lock = Lock()
_scorers: dict[tuple[Path, int, int], Scorer] = {}
NOT_BUILT = "No processed data yet. From backend/, run: uv run --locked python -m scripts.build_all"


def load_scorer(config: Settings) -> Scorer | None:
    """The deployed model, reloaded automatically when a new one is trained."""
    model_file = config.models_dir / "model.txt"
    try:
        key = (config.models_dir, model_file.stat().st_mtime_ns, (config.models_dir / 'model.json').stat().st_mtime_ns)
    except OSError:
        return None
    with _lock:
        if key not in _scorers:
            try:
                scorer = Scorer(config.models_dir)
            except (OSError, KeyError, ValueError, TypeError, LightGBMError):
                logging.exception("Could not load model artifacts")
                return None
            _scorers.clear()
            _scorers[key] = scorer
        return _scorers[key]


def get_scorer(config: Annotated[Settings, Depends(get_settings)]) -> Scorer | None:
    return load_scorer(config)


def get_db(config: Annotated[Settings, Depends(get_settings)]) -> Iterator[sqlite3.Connection]:
    if not config.database_path.is_file():
        raise HTTPException(status_code=503, detail=NOT_BUILT)
    with closing(connect(config.database_path)) as connection:
        yield connection


def read_json(path: Path) -> dict | list | None:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None


Db = Annotated[sqlite3.Connection, Depends(get_db)]
Model = Annotated[Scorer | None, Depends(get_scorer)]
Config = Annotated[Settings, Depends(get_settings)]
