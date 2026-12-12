"""Online SQLite snapshot or restore into a NEW file only."""

import sqlite3
import sys
from contextlib import closing
from pathlib import Path


def snapshot(source: Path, target: Path):
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src:
        if not src.execute("SELECT version_num FROM alembic_version").fetchone():
            raise ValueError("Missing Alembic revision")
        target.touch(mode=0o600, exist_ok=False)
        try:
            with closing(sqlite3.connect(target)) as dst:
                src.backup(dst)
                if (
                    dst.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
                    or dst.execute("PRAGMA foreign_key_check").fetchone()
                ):
                    raise ValueError("Invalid snapshot")
        except Exception:
            target.unlink()
            raise


if __name__ == "__main__":
    snapshot(Path(sys.argv[1]), Path(sys.argv[2]))
