"""Load the original Kaggle archive into one chronologically ordered DataFrame.

Only the columns needed for features, pseudonymous history, and labels are read.
Names, streets, jobs, and other unnecessary personal fields are never loaded.
"""

import numpy as np
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

from ml.preprocessing.validate_dataset import MEMBERS

COLUMNS = [
    "trans_date_trans_time", "cc_num", "merchant", "category", "amt", "gender", "state",
    "lat", "long", "city_pop", "dob", "trans_num", "merch_lat", "merch_long", "is_fraud",
]
DTYPES = {"cc_num": str, "merchant": str, "category": str, "gender": str, "state": str, "trans_num": str}
SOURCE_FILE = {MEMBERS[0]: "train_file", MEMBERS[1]: "test_file"}


def load_transactions(archive: Path, card_modulus: int = 1) -> pd.DataFrame:
    """Return both CSVs sorted by event time, with `source_file` naming the publisher partition."""
    if card_modulus < 1:
        raise ValueError("card_modulus must be positive")
    frames = []
    with ZipFile(archive) as zipped:
        for member in MEMBERS:
            with zipped.open(member) as stream:
                for frame in pd.read_csv(stream, usecols=COLUMNS, dtype=DTYPES, chunksize=50000):
                    if card_modulus > 1:
                        hashes = pd.util.hash_pandas_object(frame["cc_num"], index=False)
                        frame = frame.loc[hashes % card_modulus == 0].copy()
                    frame["source_file"] = SOURCE_FILE[member]
                    frames.append(frame)
    data = pd.concat(frames, ignore_index=True)
    data["ts"] = pd.to_datetime(data.pop("trans_date_trans_time"), format="%Y-%m-%d %H:%M:%S")
    data["dob"] = pd.to_datetime(data["dob"], format="%Y-%m-%d")
    validate_events(data)
    # Deterministic order for equal timestamps (architecture: event contract).
    return data.sort_values(["ts", "trans_num"], kind="stable").reset_index(drop=True)


def validate_events(data):
    if data.isna().any().any() or data["trans_num"].duplicated().any():
        raise ValueError("Missing fields or duplicate transaction identifiers")
    if not data["is_fraud"].isin([0, 1]).all() or not data["gender"].isin(["F", "M"]).all():
        raise ValueError("Invalid label or gender")
    for field, low, high in [("amt", 0, np.inf), ("city_pop", 0, np.inf), ("lat", -90, 90),
                             ("merch_lat", -90, 90), ("long", -180, 180), ("merch_long", -180, 180)]:
        if not (np.isfinite(data[field]) & data[field].between(low, high)).all():
            raise ValueError(f"Invalid {field}")
    if (data["dob"] > data["ts"]).any():
        raise ValueError("Birth date after transaction")
