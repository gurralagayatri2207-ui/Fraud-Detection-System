"""Offline migration for pre-API replay databases, preserving cases and notes."""
from contextlib import closing
from pathlib import Path

from app.config import get_settings
from app.db import SCHEMA, connect


def upgrade(path: Path):
    if not path.is_file():
        raise FileNotFoundError(path)
    with closing(connect(path)) as db:
        schema = db.execute("SELECT sql FROM sqlite_master WHERE name='transactions'").fetchone()[0]
        if "'api'" in schema:
            return
        if "'replay', 'simulated'" not in schema:
            raise ValueError("Unrecognized transactions schema")
        db.execute("PRAGMA foreign_keys=OFF")
        with db:
            db.execute("BEGIN IMMEDIATE")
            create = SCHEMA.split(";")[0].replace("IF NOT EXISTS transactions", "transactions_new")
            db.execute(create)
            db.execute("INSERT INTO transactions_new SELECT * FROM transactions")
            db.execute("DROP TABLE transactions")
            db.execute("ALTER TABLE transactions_new RENAME TO transactions")
            for statement in SCHEMA.split(";"):
                if statement.strip().startswith("CREATE INDEX") and "ON transactions" in statement:
                    db.execute(statement)
            if db.execute("PRAGMA foreign_key_check").fetchone():
                raise ValueError("Migration failed referential integrity check")


if __name__ == "__main__":
    upgrade(get_settings().database_path)
