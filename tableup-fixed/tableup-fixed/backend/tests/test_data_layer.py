from datetime import UTC, datetime

import pytest
import sqlalchemy as sa
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from alembic import command
from app.db_types import UTCDateTime
from app.migrations import alembic_config
from app.models import Game, User
from app.seed import seed_demo_data


def test_seed_creates_consistent_registrations(session_factory):
    with session_factory() as db:
        seed_demo_data(db)
        games = db.query(Game).all()
        assert len(games) == 3
        for game in games:
            assert game.reserved_count == len(game.registrations) > 0
            assert game.reserved_count <= game.max_players
        assert db.query(User).filter(User.discoverable.is_(True)).count() == 0


def test_seed_is_idempotent(session_factory):
    with session_factory() as db:
        seed_demo_data(db)
        seed_demo_data(db)
        assert db.query(Game).count() == 3


def test_utc_datetime_roundtrip_is_always_aware():
    engine = create_engine("sqlite://")
    meta = sa.MetaData()
    table = sa.Table("t", meta, sa.Column("id", sa.Integer, primary_key=True), sa.Column("at", UTCDateTime))
    meta.create_all(engine)
    moment = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)
    with Session(engine) as session:
        session.execute(table.insert(), [{"at": moment}, {"at": datetime(2027, 1, 1, 12, 0)}, {"at": None}])
        values = [row[0] for row in session.execute(sa.select(table.c.at).order_by(table.c.id))]
    assert values[0] == moment and values[1] == moment and values[2] is None
    assert values[0].tzinfo is not None


def test_migrations_match_models(tmp_path):
    url = f"sqlite:///{tmp_path / 'check.db'}"
    config = alembic_config(url)
    command.upgrade(config, "head")
    command.check(config)  # падает, если модели расходятся с миграциями


def test_migration_keeps_existing_data(tmp_path):
    """Регрессия: пересоздание таблицы users в SQLite не должно каскадно удалять игры и записи."""
    url = f"sqlite:///{tmp_path / 'old.db'}"
    config = alembic_config(url)
    command.upgrade(config, "0001")
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(
            sa.text(
                "INSERT INTO users (telegram_id, display_name, city, interests, experience, role, "
                "master_specialization, master_bio, created_at) VALUES "
                "(7000000000, 'Аня', 'Москва', '[\"Каркассон\"]', 'Новичок', 'player', '', '', '2026-12-01 10:00:00')"
            )
        )
        conn.execute(
            sa.text(
                "INSERT INTO games (title, description, game_type, starts_at, city, venue, max_players, "
                "reserved_count, price, experience, creator_user_id, created_at) VALUES "
                "('Т', '', 'board', '2027-01-01 10:00:00', 'Москва', 'В', 4, 1, 0, 'Любой', 1, '2026-12-01 10:00:00')"
            )
        )
        conn.execute(sa.text("INSERT INTO registrations (user_id, game_id, created_at) VALUES (1, 1, '2026-12-01')"))
    engine.dispose()

    command.upgrade(config, "head")

    engine = create_engine(url)
    with Session(engine) as db:
        user = db.query(User).one()
        assert user.telegram_id == 7_000_000_000
        assert user.interests == ["Каркассон"]
        assert user.discoverable is False
        game = db.query(Game).one()
        assert game.starts_at == datetime(2027, 1, 1, 10, 0, tzinfo=UTC)
        assert len(game.registrations) == 1
    engine.dispose()


@pytest.mark.parametrize("target", ["0001", "base"])
def test_migrations_can_be_downgraded(tmp_path, target):
    config = alembic_config(f"sqlite:///{tmp_path / 'down.db'}")
    command.upgrade(config, "head")
    command.downgrade(config, target)
