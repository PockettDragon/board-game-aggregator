from datetime import UTC, datetime, timedelta

from app.models import Game, Notification, OperatorAudit, Registration

from .conftest import ADMIN_HEADERS, approve_organizer, auth, create_game, game_payload, insert_past_game


def profile_payload(**overrides):
    payload = {
        "display_name": "Тестовый игрок",
        "city": "Москва",
        "interests": ["Каркассон", "D&D"],
        "experience": "Новичок",
        "role": "player",
        "master_specialization": "",
        "master_bio": "",
    }
    payload.update(overrides)
    return payload


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_api_requires_authentication(client):
    assert client.get("/api/games").status_code == 401


# ---------- профиль ----------


def test_profile_can_be_created_and_updated(client):
    response = client.put("/api/me", headers=auth(101), json=profile_payload())
    assert response.status_code == 200
    assert response.json()["display_name"] == "Тестовый игрок"
    assert response.json()["interests"] == ["Каркассон", "D&D"]
    assert response.json()["discoverable"] is False


def test_profile_validation(client):
    assert client.put("/api/me", headers=auth(102), json=profile_payload(display_name="  ")).status_code == 422
    assert client.put("/api/me", headers=auth(102), json=profile_payload(experience="Гуру")).status_code == 422
    assert client.put("/api/me", headers=auth(102), json=profile_payload(role="admin")).status_code == 422


def test_large_telegram_id_is_supported(client):
    response = client.get("/api/me", headers=auth(7_000_000_000))
    assert response.status_code == 200
    assert response.json()["telegram_id"] == 7_000_000_000


# ---------- поиск игроков и приватность ----------


def test_users_search_only_shows_discoverable_players_without_telegram_id(client):
    client.put("/api/me", headers=auth(111), json=profile_payload(display_name="Видимый", discoverable=True))
    client.put("/api/me", headers=auth(112), json=profile_payload(display_name="Скрытый", discoverable=False))
    response = client.get("/api/users?city=Москва", headers=auth(113))
    assert response.status_code == 200
    users = response.json()
    assert [user["display_name"] for user in users] == ["Видимый"]
    assert "telegram_id" not in users[0]
    assert "discoverable" not in users[0]


def test_users_search_excludes_self_and_filters_city(client):
    client.put("/api/me", headers=auth(121), json=profile_payload(display_name="Я", discoverable=True))
    client.put(
        "/api/me", headers=auth(122), json=profile_payload(display_name="Казанец", city="Казань", discoverable=True)
    )
    names = [user["display_name"] for user in client.get("/api/users", headers=auth(121)).json()]
    assert names == ["Казанец"]
    assert client.get("/api/users?city=Москва", headers=auth(121)).json() == []


# ---------- игры ----------


def test_game_creation_and_registration(client):
    game_id = create_game(client, 201)
    assert client.post(f"/api/games/{game_id}/registrations", headers=auth(202)).status_code == 201
    listed = client.get("/api/games", headers=auth(202))
    item = next(game for game in listed.json() if game["id"] == game_id)
    assert item["participants_count"] == 1
    assert item["available_places"] == 1
    assert item["is_registered"] is True
    assert client.delete(f"/api/games/{game_id}/registrations", headers=auth(202)).status_code == 200
    assert client.get(f"/api/games/{game_id}", headers=auth(202)).json()["participants_count"] == 0


def test_game_time_is_returned_with_utc_offset(client):
    game_id = create_game(client, 211)
    value = client.get(f"/api/games/{game_id}", headers=auth(211)).json()["starts_at"]
    parsed = datetime.fromisoformat(value)
    assert parsed.tzinfo is not None and parsed.utcoffset() == timedelta(0)


def test_game_in_the_past_cannot_be_created(client):
    past = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
    response = client.post("/api/games", headers=auth(221), json=game_payload(starts_at=past))
    assert response.status_code == 422


def test_game_with_unknown_club_is_rejected(client):
    approve_organizer(client, 222)
    response = client.post("/api/games", headers=auth(222), json=game_payload(club_id=999))
    assert response.status_code == 404


def test_duplicate_registration_is_rejected(client):
    game_id = create_game(client, 301)
    assert client.post(f"/api/games/{game_id}/registrations", headers=auth(302)).status_code == 201
    assert client.post(f"/api/games/{game_id}/registrations", headers=auth(302)).status_code == 409


def test_game_capacity_cannot_be_exceeded(client):
    game_id = create_game(client, 401, max_players=2)
    assert client.post(f"/api/games/{game_id}/registrations", headers=auth(402)).status_code == 201
    assert client.post(f"/api/games/{game_id}/registrations", headers=auth(403)).status_code == 201
    assert client.post(f"/api/games/{game_id}/registrations", headers=auth(404)).status_code == 409


def test_organizer_cannot_register_for_own_game(client):
    game_id = create_game(client, 411)
    assert client.post(f"/api/games/{game_id}/registrations", headers=auth(411)).status_code == 409


def test_registration_for_unknown_game_returns_404(client):
    assert client.post("/api/games/999/registrations", headers=auth(421)).status_code == 404


def test_cancel_without_registration_returns_404(client):
    game_id = create_game(client, 431)
    assert client.delete(f"/api/games/{game_id}/registrations", headers=auth(432)).status_code == 404


def test_cancel_frees_a_place_and_counter_stays_consistent(client, session_factory):
    game_id = create_game(client, 441, max_players=2)
    for user in (442, 443):
        assert client.post(f"/api/games/{game_id}/registrations", headers=auth(user)).status_code == 201
    assert client.post(f"/api/games/{game_id}/registrations", headers=auth(444)).status_code == 409
    assert client.delete(f"/api/games/{game_id}/registrations", headers=auth(442)).status_code == 200
    assert client.post(f"/api/games/{game_id}/registrations", headers=auth(444)).status_code == 201
    with session_factory() as db:
        game = db.get(Game, game_id)
        assert (
            len(game.active_registrations)
            == db.query(Registration).filter_by(game_id=game_id, status="registered").count()
            == 2
        )


def test_past_games_are_hidden_and_cannot_be_joined(client, session_factory):
    past_id = insert_past_game(session_factory)
    future_id = create_game(client, 451)
    ids = [game["id"] for game in client.get("/api/games", headers=auth(452)).json()]
    assert future_id in ids and past_id not in ids
    with_past = [game["id"] for game in client.get("/api/games?include_past=true", headers=auth(452)).json()]
    assert past_id in with_past
    assert client.post(f"/api/games/{past_id}/registrations", headers=auth(452)).status_code == 409


def test_games_are_sorted_and_paginated(client):
    base = datetime.now(UTC)
    ids = [
        create_game(client, 461, title=f"Игра {n}", starts_at=(base + timedelta(days=days)).isoformat())
        for n, days in enumerate((5, 3, 4), start=1)
    ]
    first_page = client.get("/api/games?limit=2", headers=auth(462)).json()
    second_page = client.get("/api/games?limit=2&offset=2", headers=auth(462)).json()
    assert [game["id"] for game in first_page] == [ids[1], ids[2]]
    assert [game["id"] for game in second_page] == [ids[0]]
    assert client.get("/api/games?limit=0", headers=auth(462)).status_code == 422
    assert client.get("/api/games?limit=101", headers=auth(462)).status_code == 422


def test_games_filters(client):
    create_game(client, 471, title="Настолка", city="Москва", game_type="board")
    create_game(client, 471, title="Ролёвка", city="Казань", game_type="rpg")
    headers = auth(472)
    assert [g["title"] for g in client.get("/api/games?game_type=rpg", headers=headers).json()] == ["Ролёвка"]
    assert [g["title"] for g in client.get("/api/games?city=каз", headers=headers).json()] == ["Ролёвка"]
    assert client.get("/api/games?game_type=chess", headers=headers).status_code == 422


def test_like_wildcards_in_city_filter_are_escaped(client):
    create_game(client, 481, city="Москва")
    assert client.get("/api/games?city=%25", headers=auth(482)).json() == []
    assert client.get("/api/games?city=_", headers=auth(482)).json() == []


def test_games_can_be_filtered_by_club(client):
    club_id = client.post(
        "/api/admin/clubs", headers=ADMIN_HEADERS, json={"name": "Клуб", "address": "Адрес", "games": ["НРИ"]}
    ).json()["id"]
    in_club = create_game(client, 491, club_id=club_id)
    create_game(client, 491)
    games = client.get(f"/api/games?club_id={club_id}", headers=auth(492)).json()
    assert [game["id"] for game in games] == [in_club]


# ---------- уведомления ----------


def test_organizer_is_notified_in_background_after_registration(client, session_factory):
    import asyncio
    from unittest.mock import AsyncMock

    from app.worker import deliver_one

    game_id = create_game(client, 501, title="Вечер игр")
    client.put("/api/me", headers=auth(502), json=profile_payload(display_name="Игрок Пётр"))
    assert client.post(f"/api/games/{game_id}/registrations", headers=auth(502)).status_code == 201
    bot = AsyncMock()
    assert asyncio.run(deliver_one(bot, session_factory))
    recipient, text = bot.send_message.await_args.args
    assert recipient == 501 and "Вечер игр" in text and "Игрок Пётр" in text


def test_no_notification_when_registration_fails(client, session_factory):
    game_id = create_game(client, 511)
    assert client.post(f"/api/games/{game_id}/registrations", headers=auth(511)).status_code == 409
    with session_factory() as db:
        assert db.query(Notification).count() == 0


# ---------- клубы ----------


def test_clubs_list_and_get(client):
    created = client.post(
        "/api/admin/clubs",
        headers=ADMIN_HEADERS,
        json={"name": "Кубик", "address": "Москва", "games": ["Стратегии"]},
    ).json()
    listed = client.get("/api/clubs", headers=auth(521)).json()
    assert [club["name"] for club in listed] == ["Кубик"]
    assert client.get(f"/api/clubs/{created['id']}", headers=auth(521)).json()["games"] == ["Стратегии"]
    assert client.get("/api/clubs/999", headers=auth(521)).status_code == 404


# ---------- админка ----------


def test_admin_requires_valid_token(client):
    assert client.get("/api/admin/games").status_code == 403
    assert client.get("/api/admin/games", headers={"X-Admin-Token": "wrong"}).status_code == 403
    assert client.get("/api/admin/users", headers=auth(1)).status_code == 403


def test_admin_is_closed_when_token_not_configured(client, monkeypatch):
    monkeypatch.setattr("app.auth.settings.admin_token", "")
    assert client.get("/api/admin/games", headers={"X-Admin-Token": ""}).status_code == 403
    assert client.get("/api/admin/games", headers=ADMIN_HEADERS).status_code == 403


def test_admin_lists_and_club_management(client):
    create_game(client, 531, title="Для админа")
    games = client.get("/api/admin/games", headers=ADMIN_HEADERS)
    assert games.status_code == 200 and games.json()[0]["title"] == "Для админа"
    users = client.get("/api/admin/users", headers=ADMIN_HEADERS).json()
    assert users[0]["telegram_id"] == 531

    club = client.post("/api/admin/clubs", headers=ADMIN_HEADERS, json={"name": "Старое", "address": "Адрес"})
    assert club.status_code == 201
    club_id = club.json()["id"]
    updated = client.put(
        f"/api/admin/clubs/{club_id}",
        headers=ADMIN_HEADERS,
        json={"name": "Новое", "address": "Адрес 2", "games": ["D&D"]},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Новое" and updated.json()["games"] == ["D&D"]
    assert (
        client.put(
            "/api/admin/clubs/999", headers=ADMIN_HEADERS, json={"name": "Нет такого", "address": "Адрес"}
        ).status_code
        == 404
    )


def test_admin_removes_publication_and_keeps_registration_history(client, session_factory):
    game_id = create_game(client, 541)
    client.post(f"/api/games/{game_id}/registrations", headers=auth(542))
    assert client.delete(f"/api/admin/games/{game_id}", headers=ADMIN_HEADERS).status_code == 200
    assert client.delete(f"/api/admin/games/{game_id}", headers=ADMIN_HEADERS).status_code == 200
    assert client.get(f"/api/games/{game_id}", headers=auth(542)).status_code == 404
    with session_factory() as db:
        assert db.query(Registration).one().status == "cancelled"
        assert db.query(OperatorAudit).filter_by(action="publication_removed", target_id=game_id).count() == 1


def test_club_reports_number_of_upcoming_games(client, session_factory):
    club_id = client.post("/api/admin/clubs", headers=ADMIN_HEADERS, json={"name": "Клуб", "address": "Адрес"}).json()[
        "id"
    ]
    create_game(client, 551, club_id=club_id)
    create_game(client, 551, club_id=club_id)
    create_game(client, 551)
    assert client.get("/api/clubs", headers=auth(552)).json()[0]["upcoming_games_count"] == 2
    assert client.get(f"/api/clubs/{club_id}", headers=auth(552)).json()["upcoming_games_count"] == 2
