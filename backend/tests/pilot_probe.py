"""Run from backend via python -m tests.pilot_probe. No external API or credentials."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from statistics import quantiles
from tempfile import TemporaryDirectory
from time import perf_counter, process_time

from . import conftest  # noqa: F401, I001

# isort: split
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from alembic import command
from app.backup import snapshot
from app.database import get_db, register_sqlite_pragmas
from app.main import app
from app.models import Game, Notification, PilotEvent, utc_now

from .conftest import ADMIN_HEADERS, auth, create_game


def probe(root):
    path = root / "pilot.db"
    config = Config("alembic.ini")
    url = f"sqlite:///{path.as_posix()}"
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    engine = create_engine(url)
    register_sqlite_pragmas(engine)
    sessions = sessionmaker(bind=engine, autoflush=False)

    def override():
        with sessions() as db:
            yield db

    app.dependency_overrides[get_db] = override
    with TestClient(app) as c:
        host = auth(101)
        viewer = auth(103)
        games = [create_game(c, 101 if i % 2 == 0 else 102) for i in range(10)]
        assert c.post("/api/events", headers=viewer, json={"kind": "open", "channel": "club"}).status_code == 204
        for index in (0, 2, 4):
            gid = games[index]
            url = f"/api/games/{gid}"
            reg = url + "/registrations"
            assert c.get(url, headers=viewer).status_code == 200
            assert c.post(reg, headers=viewer).status_code == 201
            assert c.post(reg, headers=auth(104)).status_code == 201
            assert c.post(reg, headers=auth(105)).status_code == 409
            assert c.delete(reg, headers=viewer).status_code == 200
            assert c.delete(reg, headers=viewer).status_code == 404
            assert c.post(reg, headers=viewer).status_code == 201
            move = {"venue": "New venue", "starts_at": (utc_now() + timedelta(days=5)).isoformat()}
            assert c.patch(url, headers=auth(102), json=move).status_code == 403
            assert c.patch(url, headers=host, json=move).status_code == 200
            assert c.get(url, headers=viewer).json()["venue"] == "New venue"
            with sessions.begin() as db:
                assert db.scalar(select(Notification).filter_by(game_id=gid, status="pending"))
                if index:
                    db.get(Game, gid).starts_at = utc_now() - timedelta(days=6 - index)
            if not index:
                assert (
                    c.patch(url + "/status", headers=host, json={"status": "cancelled", "reason": "Test"}).status_code
                    == 200
                )
                assert c.get(url, headers=viewer).json()["status"] == "cancelled"
            else:
                uid = c.get("/api/me", headers=viewer).json()["id"]
                assert c.patch(reg + f"/{uid}", headers=host, json={"status": "attended"}).status_code == 200
                assert c.patch(url + "/status", headers=host, json={"status": "completed"}).status_code == 200
        params = {"start": utc_now().date() - timedelta(days=9), "end": utc_now().date() + timedelta(days=9)}
        report = c.get("/api/admin/analytics", headers=ADMIN_HEADERS, params=params).json()
        assert report["visits"] == 2 and report["new_visitors"] == 1
        assert c.get("/api/admin/analytics.csv", headers=ADMIN_HEADERS, params=params).status_code == 200

        def catalog(i):
            t = perf_counter()
            result = c.get("/api/games", headers=auth(500 + i % 16))
            assert result.status_code == 200, result.status_code
            return perf_counter() - t

        for i in range(16):
            catalog(i)
        cpu = process_time()
        wall = perf_counter()
        with ThreadPoolExecutor(max_workers=16) as pool:
            durations = list(pool.map(catalog, range(160)))
        print(
            f"catalog n=160 workers=16 p95_ms={quantiles(durations, n=100)[94] * 1000:.1f} cpu_s={process_time() - cpu:.2f} wall_s={perf_counter() - wall:.2f}"
        )
        if os.name == "nt":
            import subprocess

            print(
                "peak working set bytes",
                subprocess.check_output(
                    ["powershell.exe", "-NoProfile", "-Command", f"(Get-Process -Id {os.getpid()}).PeakWorkingSet64"]
                )
                .decode()
                .strip(),
            )
        backup = root / "backup.db"
        restored = root / "restore.db"
        snapshot(path, backup)
        t = perf_counter()
        snapshot(backup, restored)
        print("backup bytes", backup.stat().st_size, "restore ms", round(1000 * (perf_counter() - t), 2))
    app.dependency_overrides.clear()
    engine.dispose()
    recovered = create_engine(f"sqlite:///{restored.as_posix()}")
    with sessionmaker(bind=recovered)() as db:
        assert db.query(Game).count() == 10
        assert db.query(PilotEvent).one().channel == "club"
        assert db.query(Notification).count() > 0
        assert sum(r.status == "attended" for g in db.query(Game) for r in g.registrations) == 2
    recovered.dispose()
    print("restore verified")


if __name__ == "__main__":
    with TemporaryDirectory() as root:
        probe(Path(root))
