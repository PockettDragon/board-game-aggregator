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
        "PLAYER_SEARCH_ENABLED": "true",
    }
)

from datetime import UTC, datetime, timedelta  # noqa: E402
from uuid import uuid4  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402
from sqlalchemy.schema import CreateSchema, DropSchema  # noqa: E402

from app.database import Base, get_db, register_sqlite_pragmas  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Game, User  # noqa: E402
from app.request_limits import rates  # noqa: E402

ADMIN_HEADERS = {"X-Admin-Token": os.environ["ADMIN_TOKEN"]}


@pytest.fixture
def session_factory():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    register_sqlite_pragmas(engine)
    Base.metadata.create_all(bind=engine)
    yield sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture(autouse=True)
def reset_request_rates():
    rates.reset()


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


@pytest.fixture(params=["sqlite", "postgresql"])
def integration_database_url(request, tmp_path):
    if request.param == "sqlite":
        yield f"sqlite:///{tmp_path / 'integration.db'}"
        return
    database_url = os.environ.get("TABLEUP_TEST_POSTGRES_URL")
    if database_url is None:
        pytest.skip("TABLEUP_TEST_POSTGRES_URL не задан")
    url = make_url(database_url)
    schema = f"tableup_test_{uuid4().hex}"
    engine = create_engine(url)
    try:
        with engine.begin() as conn:
            conn.execute(CreateSchema(schema))
        isolated_url = url.update_query_dict({"options": f"-csearch_path={schema}"})
        try:
            yield isolated_url.render_as_string(hide_password=False)
        finally:
            with engine.begin() as conn:
                conn.execute(DropSchema(schema, cascade=True))
    finally:
        engine.dispose()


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


def approve_organizer(client, telegram_id: int) -> int:
    user = client.get("/api/me", headers=auth(telegram_id)).json()
    response = client.patch(
        f"/api/admin/users/{user['id']}/access",
        headers=ADMIN_HEADERS,
        json={"organizer_approved": True},
    )
    assert response.status_code == 200, response.text
    return user["id"]


def create_game(client, creator_id: int, **overrides) -> int:
    approve_organizer(client, creator_id)
    if club_id := overrides.get("club_id"):
        approved = client.patch(
            f"/api/admin/clubs/{club_id}/access", headers=ADMIN_HEADERS, json={"pilot_approved": True}
        )
        assert approved.status_code == 200, approved.text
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
