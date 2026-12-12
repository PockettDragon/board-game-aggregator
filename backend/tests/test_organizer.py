from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from app.models import Game, GameEdit, GameTransition, Notification, User
from app.routers import games

from .conftest import ADMIN_HEADERS, approve_organizer, auth, create_game, game_payload


def test_private_lists_include_history_and_paginate(client):
    owner, player = auth(3101), auth(3102)
    mine = "/api/games/mine?scope="
    assert client.get(mine + "organized", headers=player).status_code == 403
    assert client.get(mine + "registered", headers=player).json() == []
    first = create_game(client, 3101)
    second = create_game(client, 3101)
    create_game(client, 3103)
    url = f"/api/games/{first}"
    assert client.post(url + "/registrations", headers=player).status_code == 201
    cancellation = {"status": "cancelled", "reason": "Площадка закрыта"}
    assert client.patch(url + "/status", headers=owner, json=cancellation).status_code == 200
    assert client.patch(url + "/status", headers=owner, json={**cancellation, "reason": "Другое"}).status_code == 200
    assert client.get(url, headers=player).json()["cancellation_reason"] == cancellation["reason"]
    assert client.get(url, headers=auth(997712)).json()["cancellation_reason"] == ""
    assert client.patch(url, headers=owner, json={"title": "Редакция"}).status_code == 409
    assert client.post(url + "/registrations", headers=player).status_code == 409
    assert [g["id"] for g in client.get(mine + "organized", headers=owner).json()] == [second, first]
    assert [g["id"] for g in client.get(mine + "organized&limit=1&offset=1", headers=owner).json()] == [first]
    history = client.get(mine + "registered", headers=player).json()
    assert [(g["id"], g["status"], g["registration_status"]) for g in history] == [(first, "cancelled", "cancelled")]


def test_atomic_edits_and_personal_data_cleanup(client, session_factory):
    owner = auth(3110)
    meeting = create_game(client, 3110)
    url = f"/api/games/{meeting}"
    approve_organizer(client, 3111)
    for player in (3111, 3112):
        assert client.post(url + "/registrations", headers=auth(player)).status_code == 201
    update = {
        "title": "Новая игра",
        "venue": "Новый адрес",
        "entrance": "Вход Б",
        "starts_at": (datetime.now(UTC) + timedelta(days=4)).isoformat(),
    }
    assert client.patch(url, headers=auth(3111), json=update).status_code == 403
    assert client.patch(url, headers=owner, json={**update, "max_players": 1}).status_code == 409
    assert client.get(url, headers=owner).json()["venue"] != update["venue"]
    for _ in range(2):
        changed = client.patch(url, headers=owner, json=update)
        assert changed.status_code == 200, changed.text
        assert changed.json()["available_places"] == 0
    assert client.get(url, headers=auth(3111)).json()["venue"] == update["venue"]
    with session_factory() as db:
        event = db.query(GameEdit).one()
        assert event.before["venue"] == "Тестовая площадка" and event.after == update
        assert event.actor_user_id == changed.json()["organizer_id"]
        assert db.query(Notification).filter_by(kind="changed").count() == 2
    case = client.post("/api/me/privacy-requests", headers=owner, json={"kind": "erase"}).json()
    assert client.post(f"/api/admin/privacy-requests/{case['id']}/complete", headers=ADMIN_HEADERS).status_code == 200
    with session_factory() as db:
        assert db.get(Game, meeting).entrance == ""
        assert db.query(GameEdit).count() == 0


@pytest.mark.parametrize(
    "bad",
    [
        {},
        {"creator_user_id": 1},
        {"starts_at": "2000-01-01T10:00:00Z"},
        {"title": None},
        {"price": -1},
        {"status": "completed"},
        {"duration_minutes": 0},
    ],
)
def test_bad_changes_rejected(client, bad):
    meeting = create_game(client, 3120)
    assert client.patch(f"/api/games/{meeting}", headers=auth(3120), json=bad).status_code == 422


def test_pilot_open_publication_and_cancellation(client, session_factory, monkeypatch):
    owner = auth(3130)
    user_id = approve_organizer(client, 3130)
    club = client.post("/api/admin/clubs", headers=ADMIN_HEADERS, json={"name": "Клуб", "address": "Адрес"}).json()
    monkeypatch.setattr(games, "settings", SimpleNamespace(is_production=True))
    data = game_payload(
        venue=club["address"],
        club_id=club["id"],
        duration_minutes=90,
        participation_rules="Открытый стол",
        price_details="Бесплатно",
        entrance="Вход Б",
    )
    assert client.post("/api/games", headers=owner, json=data).status_code == 422
    with session_factory() as db:
        db.get(User, user_id).organizer_contact = "https://t.me/tableup_test"
        db.commit()
    assert client.post("/api/games", headers=owner, json=data).status_code == 403
    assert (
        client.patch(
            f"/api/admin/clubs/{club['id']}/access", headers=ADMIN_HEADERS, json={"pilot_approved": True}
        ).status_code
        == 200
    )
    response = client.post("/api/games", headers=owner, json=data)
    assert response.status_code == 201, response.text
    url = f"/api/games/{response.json()['id']}"
    for changes in (
        {"venue": "Другой адрес"},
        {"city": "Тула"},
        {"club_id": None},
        {"solo_welcome": False},
        {"price_details": "   "},
        {"duration_minutes": None},
    ):
        assert client.patch(url, headers=owner, json=changes).status_code == 422
    assert client.patch(url + "/status", headers=owner, json={"status": "cancelled", "reason": " "}).status_code == 422


def test_attendance_corrections_have_history_and_exclude_withdrawals(client, session_factory):
    owner = auth(3140)
    meeting = create_game(client, 3140)
    url = f"/api/games/{meeting}"
    participants = url + "/registrations"
    for player in (3141, 3142):
        assert client.post(participants, headers=auth(player)).status_code == 201
    assert client.delete(participants, headers=auth(3142)).status_code == 200
    records = client.get(participants, headers=owner).json()
    with session_factory() as db:
        db.get(Game, meeting).starts_at = datetime.now(UTC) - timedelta(minutes=1)
        db.commit()
    assert client.patch(url, headers=owner, json={"price": 200}).status_code == 409
    assert (
        client.patch(f"{participants}/{records[1]['user_id']}", headers=owner, json={"status": "no_show"}).status_code
        == 409
    )
    for status in ("no_show", "attended", "attended", "no_show"):
        assert (
            client.patch(f"{participants}/{records[0]['user_id']}", headers=owner, json={"status": status}).status_code
            == 200
        )
    with session_factory() as db:
        history = (
            db.query(GameTransition)
            .filter(GameTransition.status.in_(["attended", "no_show"]))
            .order_by(GameTransition.id)
            .all()
        )
        assert [(h.previous_status, h.status) for h in history] == [
            ("registered", "no_show"),
            ("no_show", "attended"),
            ("attended", "no_show"),
        ]
        assert all(h.actor_user_id == db.get(Game, meeting).creator_user_id for h in history)
    assert (
        client.patch(
            url + "/status", headers=owner, json={"status": "cancelled", "reason": "Не состоялась"}
        ).status_code
        == 200
    )
    assert all(r["status"] == "cancelled" for r in client.get(participants, headers=owner).json())


def test_revoked_access_stops_new_bookings_only(client):
    owner = approve_organizer(client, 3200)
    club = client.post("/api/admin/clubs", headers=ADMIN_HEADERS, json={"name": "Тест", "address": "Адрес"}).json()[
        "id"
    ]
    game = create_game(client, 3200, club_id=club)
    url = f"/api/games/{game}/registrations"
    assert client.post(url, headers=auth(3201)).status_code == 201
    for target, change in [
        (f"clubs/{club}", {"pilot_approved": False}),
        (f"users/{owner}", {"organizer_approved": False}),
        (f"users/{owner}", {"blocked": True}),
    ]:
        path = f"/api/admin/{target}/access"
        assert client.patch(path, headers=ADMIN_HEADERS, json=change).status_code == 200
        assert client.post(url, headers=auth(3202)).status_code == 403
        if "blocked" in change:
            assert client.delete(url, headers=auth(3201)).status_code == 200
        assert client.patch(path, headers=ADMIN_HEADERS, json={k: not v for k, v in change.items()}).status_code == 200
    assert client.post(url, headers=auth(3202)).status_code == 201
