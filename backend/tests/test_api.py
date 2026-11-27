from datetime import datetime, timedelta, timezone
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


@pytest.fixture
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def auth(user_id: int):
    return {"X-Dev-User-Id": str(user_id)}


def game_payload(max_players: int = 2):
    return {"title": "Тестовая игра", "description": "Проверка записи", "game_type": "board", "starts_at": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(), "city": "Москва", "venue": "Тестовая площадка", "max_players": max_players, "price": 0, "experience": "Любой"}


def test_profile_can_be_created_and_updated(client):
    response = client.put("/api/me", headers=auth(101), json={"display_name": "Тестовый игрок", "city": "Москва", "interests": ["Каркассон", "D&D"], "experience": "Новичок", "role": "player", "master_specialization": "", "master_bio": ""})
    assert response.status_code == 200
    assert response.json()["display_name"] == "Тестовый игрок"
    assert response.json()["interests"] == ["Каркассон", "D&D"]


def test_game_creation_and_registration(client):
    created = client.post("/api/games", headers=auth(201), json=game_payload())
    assert created.status_code == 201
    game_id = created.json()["id"]
    joined = client.post(f"/api/games/{game_id}/registrations", headers=auth(202))
    assert joined.status_code == 201
    listed = client.get("/api/games", headers=auth(202))
    item = next(game for game in listed.json() if game["id"] == game_id)
    assert item["participants_count"] == 1
    assert item["available_places"] == 1
    assert item["is_registered"] is True
    assert client.delete(f"/api/games/{game_id}/registrations", headers=auth(202)).status_code == 200


def test_duplicate_registration_is_rejected(client):
    game_id = client.post("/api/games", headers=auth(301), json=game_payload()).json()["id"]
    assert client.post(f"/api/games/{game_id}/registrations", headers=auth(302)).status_code == 201
    assert client.post(f"/api/games/{game_id}/registrations", headers=auth(302)).status_code == 409


def test_game_capacity_cannot_be_exceeded(client):
    game_id = client.post("/api/games", headers=auth(401), json=game_payload(max_players=2)).json()["id"]
    assert client.post(f"/api/games/{game_id}/registrations", headers=auth(402)).status_code == 201
    assert client.post(f"/api/games/{game_id}/registrations", headers=auth(403)).status_code == 201
    assert client.post(f"/api/games/{game_id}/registrations", headers=auth(404)).status_code == 409


def test_api_requires_authentication(client):
    assert client.get("/api/games").status_code == 401
