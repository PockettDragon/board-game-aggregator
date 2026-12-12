from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db, register_sqlite_pragmas
from app.main import app
from app.models import Game, GameTransition, User

from .conftest import auth, create_game


@pytest.fixture
def persisted_client(integration_database_url):
    engine = create_engine(integration_database_url)
    register_sqlite_pragmas(engine)
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, autoflush=False)

    def override():
        with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = override
    try:
        with TestClient(app) as client:
            yield client, sessions
    finally:
        app.dependency_overrides.pop(get_db)
        engine.dispose()


def concurrent(*requests):
    ready = Barrier(len(requests))

    def execute(request):
        ready.wait(timeout=10)
        return request().status_code

    with ThreadPoolExecutor(max_workers=len(requests)) as executor:
        return sorted(executor.map(execute, requests))


def test_twenty_requests_for_last_place_and_double_cancel(persisted_client):
    client, sessions = persisted_client
    owner, first_player = 1001, 1002
    game_id = create_game(client, owner)
    url = f"/api/games/{game_id}/registrations"
    assert client.post(url, headers=auth(first_player)).status_code == 201
    assert concurrent(*(lambda user=user: client.post(url, headers=auth(user)) for user in range(1100, 1120))) == [
        201,
        *([409] * 19),
    ]

    assert concurrent(*(lambda: client.delete(url, headers=auth(first_player)) for _ in range(2))) == [200, 404]
    assert client.post(url, headers=auth(first_player)).status_code == 201
    with sessions() as db:
        game = db.get(Game, game_id)
        assert len(game.active_registrations) == 2
        registration = next(item for item in game.registrations if item.user.telegram_id == first_player)
        history = db.query(GameTransition).filter_by(registration_id=registration.id).order_by(GameTransition.id).all()
        assert [(item.previous_status, item.status) for item in history] == [
            (None, "registered"),
            ("registered", "cancelled"),
            ("cancelled", "registered"),
        ]
        assert all(item.actor_user_id == registration.user_id and item.changed_at.tzinfo == UTC for item in history)


def test_two_first_requests_create_one_profile(persisted_client):
    client, sessions = persisted_client
    user = 1200
    assert concurrent(*(lambda: client.get("/api/me", headers=auth(user)) for _ in range(2))) == [200, 200]
    with sessions() as db:
        assert db.query(User).filter_by(telegram_id=user).count() == 1


def test_cancel_game_competes_with_registration(persisted_client):
    client, sessions = persisted_client
    game_id = create_game(client, 1300, max_players=1)
    url = f"/api/games/{game_id}"
    results = concurrent(
        lambda: client.post(f"{url}/registrations", headers=auth(1301)),
        lambda: client.patch(f"{url}/status", headers=auth(1300), json={"status": "cancelled"}),
    )
    assert results in ([200, 201], [200, 409])
    with sessions() as db:
        game = db.get(Game, game_id)
        assert game.status == "cancelled"
        assert game.active_registrations == []
        if results == [200, 201]:
            assert game.registrations[0].status == "cancelled"
    assert client.post(f"{url}/registrations", headers=auth(1302)).status_code == 409
    assert client.get("/api/games", headers=auth(1302)).json() == []


def test_capacity_reduction_competes_with_registration(persisted_client):
    client, sessions = persisted_client
    game_id = create_game(client, 1400)
    url = f"/api/games/{game_id}"
    assert client.post(f"{url}/registrations", headers=auth(1401)).status_code == 201
    result = concurrent(
        lambda: client.post(f"{url}/registrations", headers=auth(1402)),
        lambda: client.patch(f"{url}/capacity", headers=auth(1400), json={"max_players": 1}),
    )
    assert result in ([200, 409], [201, 409])
    with sessions() as db:
        game = db.get(Game, game_id)
        assert len(game.active_registrations) == game.max_players


def test_attendance_requires_owner_and_start(persisted_client):
    client, sessions = persisted_client
    game_id = create_game(client, 1500)
    url = f"/api/games/{game_id}"
    assert client.post(f"{url}/registrations", headers=auth(1501)).status_code == 201
    profile = client.get("/api/me", headers=auth(1501)).json()
    attendance = f"{url}/registrations/{profile['id']}"
    outcome = {"status": "attended"}
    assert client.patch(attendance, headers=auth(1501), json=outcome).status_code == 403
    assert client.patch(attendance, headers=auth(1500), json=outcome).status_code == 409
    assert client.patch(f"{url}/status", headers=auth(1500), json={"status": "completed"}).status_code == 409
    with sessions() as db:
        db.get(Game, game_id).starts_at = datetime.now(UTC) - timedelta(minutes=1)
        db.commit()
    assert client.delete(f"{url}/registrations", headers=auth(1501)).status_code == 409
    assert client.patch(f"{url}/status", headers=auth(1500), json={"status": "completed"}).status_code == 200
    assert client.patch(attendance, headers=auth(1500), json=outcome).status_code == 200
    assert client.patch(attendance, headers=auth(1500), json=outcome).status_code == 200
    assert client.post(f"{url}/registrations", headers=auth(1502)).status_code == 409
    assert client.get(url, headers=auth(1501)).json()["registration_status"] == "attended"
    with sessions() as db:
        assert db.query(GameTransition).filter_by(game_id=game_id, status="attended").count() == 1
