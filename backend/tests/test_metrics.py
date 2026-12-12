import csv
from datetime import timedelta
from io import StringIO

import pytest

from app.backup import snapshot
from app.config import settings
from app.models import Game, OperatorAudit, PilotEvent, Registration, User, utc_now
from app.routers.analytics import MOSCOW, safe

from .conftest import ADMIN_HEADERS, auth, create_game


def test_pilot_report(client, session_factory, monkeypatch):
    player = auth(987654321)
    owner = auth(876543210)
    game = create_game(client, 876543210, title="=HIDDEN()")
    path = f"/api/games/{game}/registrations"
    event = {"kind": "open", "channel": "rudn"}
    monkeypatch.setattr(settings, "rules_version", "v1")
    assert client.post("/api/events", headers=player, json=event).status_code == 403
    monkeypatch.setattr(settings, "rules_version", "")
    for item in (event, event, {"kind": "view", "game_id": game}):
        assert client.post("/api/events", headers=player, json=item).status_code == 204
    assert client.post(path, headers=player).status_code == 201
    assert client.delete(path, headers=player).status_code == 200
    assert client.post(path, headers=player).status_code == 201
    second = create_game(client, 876543210)
    removed = create_game(client, 876543210)
    now = utc_now()
    with session_factory() as db:
        assert db.query(PilotEvent).count() == 2
        one, two, three = [db.get(Game, i) for i in (game, second, removed)]
        one.starts_at = now - timedelta(days=40)
        two.starts_at = now - timedelta(days=30)
        three.starts_at = now - timedelta(days=20)
        one.status = two.status = "completed"
        three.status = "cancelled"
        one.max_players = 4
        one.registrations[0].status = "attended"
        db.add(Registration(game_id=second, user_id=one.registrations[0].user_id, status="attended"))
        for status in ("registered", "no_show"):
            db.add(Registration(game_id=game, user=User(), status=status))
        db.commit()
    params = {"start": (now - timedelta(days=41)).date(), "end": now.date() + timedelta(days=2)}
    url = "/api/admin/analytics"
    for endpoint in (url, url + ".csv"):
        assert client.get(endpoint, headers=owner, params=params).status_code == 403
    report = client.get(url, headers=ADMIN_HEADERS, params=params).json()
    assert report["visits"] == 2 and report["new_visitors"] == 1
    assert report["attendance"]["rate"] == 0.5
    assert report["repeat_28d"]["rate"] == 1 and report["repeat_with_opportunity"]["rate"] == 1
    assert report["no_show"] == report["unknown"] == report["player_cancellations"] == report["cancelled_games"] == 1
    assert report["fill"]["rate"] == 4 / 6
    assert report["needs_review"] == [{"game_id": game, "unknown": 1, "status": "completed"}]
    assert report["channels"]["rudn"]["registered"] == 1 and report["repeat_publishers"]["rate"] == 1
    data = client.get(url + ".csv", headers=ADMIN_HEADERS, params=params)
    assert data.status_code == 200
    assert all(value not in data.text for value in ("987654321", "876543210", "HIDDEN", settings.admin_token))
    rows = list(csv.DictReader(StringIO(data.content.decode("utf-8-sig"))))
    assert len(rows) == 5 and rows[0]["history_utc"].count("registered") == 2
    assert rows[0]["player"] == rows[3]["player"]
    assert safe(" =SUM(2)") == "' =SUM(2)"
    with session_factory() as db:
        assert db.query(OperatorAudit).filter_by(action="analytics_exported").count() == 1


def test_empty_and_moscow_boundary(client):
    date = utc_now().astimezone(MOSCOW).date()
    report = client.get(
        "/api/admin/analytics", headers=ADMIN_HEADERS, params={"start": date, "end": date + timedelta(days=1)}
    )
    assert report.json()["attendance"]["rate"] is None
    assert (
        client.get("/api/admin/analytics", headers=ADMIN_HEADERS, params={"start": date, "end": date}).status_code
        == 422
    )


def test_backup(tmp_path):
    import sqlite3
    from contextlib import closing

    source = tmp_path / "source.db"
    copy = tmp_path / "copy.db"
    with closing(sqlite3.connect(source)) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TABLE alembic_version AS SELECT '0007' AS version_num")
        db.commit()
        snapshot(source, copy)
        with pytest.raises(FileExistsError):
            snapshot(source, copy)
    with closing(sqlite3.connect(copy)) as db:
        assert db.execute("SELECT version_num FROM alembic_version").fetchone() == ("0007",)


def test_readiness_with_database_failure(client, monkeypatch, session_factory):
    from sqlalchemy.exc import OperationalError

    from app import main

    monkeypatch.setattr(main, "SessionLocal", session_factory)
    assert client.get("/api/ready").status_code == 200

    def unavailable():
        raise OperationalError("private connection", None, Exception())

    monkeypatch.setattr(main, "SessionLocal", unavailable)
    assert client.get("/api/ready").json() == {"status": "unavailable"}
    assert client.get("/api/ready").status_code == 503
    assert client.get("/api/health").status_code == 200
