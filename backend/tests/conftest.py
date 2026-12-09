import os

# Настройки должны быть заданы ДО импорта app: Settings создаётся при импорте.
os.environ.update(
    {
        "APP_ENV": "development",
        "DEV_AUTH_ENABLED": "true",
        "SEED_DEMO_DATA": "false",
        "AUTO_MIGRATE": "false",
        "BOT_TOKEN": "",
        "ADMIN_TOKEN": "test-admin-token-1234567890",
        "DATABASE_URL": "sqlite://",
    }
)

from datetime import UTC, datetime, timedelta  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.database import Base, get_db, register_sqlite_pragmas  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Game, User  # noqa: E402

ADMIN_HEADERS = {"X-Admin-Token": os.environ["ADMIN_TOKEN"]}


@pytest.fixture
def session_factory():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    register_sqlite_pragmas(engine)
    Base.metadata.create_all(bind=engine)
    yield sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def client(session_factory):
    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def auth(user_id: int) -> dict[str, str]:
    return {"X-Dev-User-Id": str(user_id)}


def game_payload(max_players: int = 2, **overrides):
    payload = {
        "title": "Тестовая игра",
        "description": "Проверка записи",
        "game_type": "board",
        "starts_at": (datetime.now(UTC) + timedelta(days=2)).isoformat(),
        "city": "Москва",
        "venue": "Тестовая площадка",
        "max_players": max_players,
        "price": 0,
        "experience": "Любой",
    }
    payload.update(overrides)
    return payload


def create_game(client, creator_id: int, **overrides) -> int:
    response = client.post("/api/games", headers=auth(creator_id), json=game_payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()["id"]


def insert_past_game(session_factory, creator_telegram_id: int = 9001, **fields) -> int:
    """Игры в прошлом API создать не даёт, поэтому кладём напрямую в БД."""
    with session_factory() as db:
        user = db.query(User).filter_by(telegram_id=creator_telegram_id).first()
        if user is None:
            user = User(telegram_id=creator_telegram_id, display_name="Организатор")
            db.add(user)
            db.flush()
        game = Game(
            title=fields.get("title", "Прошедшая игра"),
            game_type="board",
            starts_at=datetime.now(UTC) - timedelta(days=1),
            city="Москва",
            venue="Площадка",
            max_players=4,
            creator_user_id=user.id,
        )
        db.add(game)
        db.commit()
        return game.id
