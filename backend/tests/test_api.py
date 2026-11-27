from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl, urlencode
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.auth import validate_telegram_init_data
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


def signed_init_data(token: str, auth_date: int) -> str:
    fields = {
        "auth_date": str(auth_date),
        "user": json.dumps({"id": 987654, "first_name": "Тест"}, ensure_ascii=False, separators=(",", ":")),
    }
    check = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    signature = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode({**fields, "hash": signature})


def test_telegram_init_data_signature_is_validated():
    token = "123456:example-bot-token"
    init_data = signed_init_data(token, int(time.time()))
    result = validate_telegram_init_data(init_data, token, 300)
    assert result["telegram_id"] == 987654
    assert result["user"]["first_name"] == "Тест"


def test_forged_telegram_init_data_is_rejected():
    token = "123456:example-bot-token"
    params = dict(parse_qsl(signed_init_data(token, int(time.time()))))
    params["user"] = json.dumps({"id": 111111, "first_name": "Подмена"}, ensure_ascii=False)
    with pytest.raises(ValueError, match="подпись"):
        validate_telegram_init_data(urlencode(params), token, 300)


def test_expired_telegram_init_data_is_rejected():
    token = "123456:example-bot-token"
    init_data = signed_init_data(token, int(time.time()) - 600)
    with pytest.raises(ValueError, match="истёк"):
        validate_telegram_init_data(init_data, token, 60)
