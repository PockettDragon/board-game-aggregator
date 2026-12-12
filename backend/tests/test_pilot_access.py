from datetime import UTC, datetime, timedelta

from app.config import settings
from app.models import Game, OperatorAudit, Registration, User
from app.request_limits import MAX_WRITE_BYTES

from .conftest import ADMIN_HEADERS, approve_organizer, auth, create_game, game_payload
from .test_api import profile_payload


def test_publication_requires_operator_approval_and_approved_club(client):
    organizer = auth(7800)
    assert client.put("/api/me", headers=organizer, json=profile_payload(role="organizer")).status_code == 200
    assert client.post("/api/games", headers=organizer, json=game_payload()).status_code == 403
    organizer_id = approve_organizer(client, 7800)
    club = client.post("/api/admin/clubs", headers=ADMIN_HEADERS, json={"name": "Площадка", "address": "Москва"}).json()
    payload = game_payload(club_id=club["id"])
    assert client.post("/api/games", headers=organizer, json=payload).status_code == 403
    assert (
        client.patch(
            f"/api/admin/clubs/{club['id']}/access", headers=ADMIN_HEADERS, json={"pilot_approved": True}
        ).status_code
        == 200
    )
    assert client.post("/api/games", headers=organizer, json=payload).status_code == 201
    assert (
        client.patch(
            f"/api/admin/users/{organizer_id}/access", headers=ADMIN_HEADERS, json={"organizer_approved": False}
        ).status_code
        == 200
    )
    assert client.post("/api/games", headers=organizer, json=payload).status_code == 403


def test_only_owner_and_operator_access_attendance(client, session_factory):
    meeting = create_game(client, 7810)
    approve_organizer(client, 7811)
    assert client.post(f"/api/games/{meeting}/registrations", headers=auth(7812)).status_code == 201
    participant = client.get("/api/me", headers=auth(7812)).json()
    participants = f"/api/games/{meeting}/registrations"
    assert client.get(participants, headers=auth(7811)).status_code == 403
    assert client.get(participants, headers=auth(7812)).status_code == 403
    assert (
        client.patch(f"/api/games/{meeting}/status", headers=auth(7811), json={"status": "cancelled"}).status_code
        == 403
    )
    record = client.get(participants, headers=auth(7810)).json()[0]
    assert record == {"user_id": participant["id"], "status": "registered", "display_name": "Игрок"}
    with session_factory() as db:
        db.get(Game, meeting).starts_at = datetime.now(UTC) - timedelta(minutes=5)
        db.commit()
    assert (
        client.patch(f"{participants}/{participant['id']}", headers=auth(7811), json={"status": "attended"}).status_code
        == 403
    )
    assert client.get(f"/api/admin/games/{meeting}/registrations", headers=ADMIN_HEADERS).status_code == 200
    assert (
        client.patch(
            f"/api/admin/games/{meeting}/registrations/{participant['id']}",
            headers=ADMIN_HEADERS,
            json={"status": "attended"},
        ).status_code
        == 200
    )


def test_rules_and_separate_consent_are_versioned(client, monkeypatch):
    monkeypatch.setattr(settings, "rules_version", "test-rules-1")
    monkeypatch.setattr(settings, "consent_version", "test-consent-1")
    headers = auth(7820)
    assert client.put("/api/me", headers=headers, json=profile_payload()).status_code == 403
    assert client.put("/api/me/policy", headers=headers, json={"rules_version": "old"}).status_code == 409
    accepted = client.put("/api/me/policy", headers=headers, json={"rules_version": "test-rules-1"}).json()
    assert accepted["rules_version"] == "test-rules-1"
    assert accepted["consent_version"] is None
    assert client.put("/api/me", headers=headers, json=profile_payload()).status_code == 403
    assert (
        client.put(
            "/api/me/policy",
            headers=headers,
            json={"rules_version": "test-rules-1", "consent_version": "test-consent-1"},
        ).status_code
        == 200
    )
    assert client.put("/api/me", headers=headers, json=profile_payload()).status_code == 200


def test_privacy_requests_remain_available_when_blocked_and_erase_keeps_history(client, session_factory):
    organizer = 7830
    headers = auth(7831)
    meeting = create_game(client, organizer)
    assert client.post(f"/api/games/{meeting}/registrations", headers=headers).status_code == 201
    user_id = client.get("/api/me", headers=headers).json()["id"]
    requests = "/api/me/privacy-requests"
    export = client.post(requests, headers=headers, json={"kind": "export"})
    assert export.status_code == 201
    case = export.json()["id"]
    repeat = client.post(requests, headers=headers, json={"kind": "export"})
    assert repeat.status_code == 200 and repeat.json()["id"] == case
    assert client.get(f"{requests}/{case}/export", headers=headers).status_code == 409
    assert client.get(f"{requests}/{case}/export", headers=auth(organizer)).status_code == 404
    assert client.post(f"/api/admin/privacy-requests/{case}/complete", headers=ADMIN_HEADERS).status_code == 200
    data = client.get(f"{requests}/{case}/export", headers=headers).json()
    assert data["profile"]["telegram_id"] == 7831
    assert data["registrations"][0]["game_id"] == meeting
    assert (
        client.patch(f"/api/admin/users/{user_id}/access", headers=ADMIN_HEADERS, json={"blocked": True}).status_code
        == 200
    )
    assert client.get("/api/games", headers=headers).status_code == 403
    erase = client.post(requests, headers=headers, json={"kind": "erase"})
    assert erase.status_code == 201
    assert (
        client.post(f"/api/admin/privacy-requests/{erase.json()['id']}/complete", headers=ADMIN_HEADERS).status_code
        == 200
    )
    with session_factory() as db:
        old_user = db.get(User, user_id)
        assert old_user.telegram_id is None and old_user.display_name == "Удалённый профиль"
        assert db.query(Registration).filter_by(user_id=user_id, game_id=meeting).one().status == "cancelled"
        assert db.query(OperatorAudit).filter_by(action="privacy_erase_completed").count() == 1
    assert client.get(f"{requests}/{case}/export", headers=headers).status_code == 404


def test_api_budget_counts_verified_members_separately_and_caps_body(client, monkeypatch):
    monkeypatch.setattr("app.auth.GAME_WRITE_RATE", 1)
    meeting = create_game(client, 7840)
    endpoint = f"/api/games/{meeting}/registrations"
    assert client.post(endpoint, headers=auth(7841)).status_code == 201
    rejected = client.post(endpoint, headers=auth(7841))
    assert rejected.status_code == 429 and rejected.headers["retry-after"]
    assert client.post(endpoint, headers=auth(7842)).status_code == 201
    too_large = client.put("/api/me", headers=auth(7841), json={"display_name": "x" * MAX_WRITE_BYTES})
    assert too_large.status_code == 413
    assert too_large.headers["x-content-type-options"] == "nosniff"
    assert too_large.headers["cache-control"] == "no-store"
    validation = client.put("/api/me", headers=auth(7841), json=profile_payload(experience="Sample"))
    assert validation.status_code == 422
    assert "input" not in validation.json()["detail"][0]
    assert "Sample" not in validation.text


def test_player_search_is_off_unless_enabled(client, monkeypatch):
    monkeypatch.setattr(settings, "player_search_enabled", False)
    first, second = auth(7850), auth(7851)
    response = client.put("/api/me", headers=first, json=profile_payload(discoverable=True))
    assert response.status_code == 200 and response.json()["discoverable"] is False
    assert client.get("/api/users", headers=second).json() == []


def test_access_and_polling_logs_discard_request_metadata():
    import logging

    from app.bot import TelegramLogRedaction
    from app.main import AccessLogRedaction

    access = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        "server.py",
        1,
        "%s %s %s %s %s",
        ("203.0.113.1", "GET", "/api/policy?city=Demo", "1.1", 200),
        None,
    )
    assert AccessLogRedaction().filter(access)
    assert access.args == ("-", "GET", "/", "1.1", 200)
    polling = logging.LogRecord(
        "aiogram.dispatcher",
        logging.ERROR,
        "dispatcher.py",
        1,
        "Request details: %s",
        ("sample",),
        None,
    )
    assert TelegramLogRedaction().filter(polling)
    assert not polling.args and "sample" not in polling.getMessage()
