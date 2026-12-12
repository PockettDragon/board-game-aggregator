import asyncio
from datetime import timedelta
from unittest.mock import AsyncMock

import pytest
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from aiogram.methods import SendMessage

from app.bot import enable_delivery, start_game
from app.models import Notification, Registration, TelegramAccess, utc_now
from app.worker import MAX_ATTEMPTS, claim, deliver_one

from .conftest import ADMIN_HEADERS, auth, create_game

QUEUE = "/api/admin/notifications/undelivered"


@pytest.fixture
def game(client, monkeypatch):
    monkeypatch.setattr("app.config.settings.webapp_url", "https://example.test/mini?pilot=1")
    path = f"/api/games/{create_game(client, 101)}"
    assert client.post(path + "/registrations", headers=auth(102)).status_code == 201
    return path


def send(bot, factory):
    return asyncio.run(deliver_one(bot, factory))


def test_lease_recovers_after_restart(game, session_factory):
    job_id, attempt = claim(session_factory)
    assert attempt == 1
    bot = AsyncMock()
    assert send(bot, session_factory)
    assert not send(bot, session_factory)
    with session_factory.begin() as db:
        item = db.get(Notification, job_id)
        item.available_at = utc_now() - timedelta(seconds=1)
    assert send(bot, session_factory)
    with session_factory() as db:
        item = db.get(Notification, job_id)
        assert item.status == "sent" and item.attempts == 2 and item.sent_at
    assert not send(bot, session_factory)


def test_rate_limited_then_timeout(game, session_factory, caplog):
    bot = AsyncMock()
    bot.send_message.side_effect = TelegramRetryAfter(
        method=SendMessage(chat_id=101, text="sensitive"), message="sensitive", retry_after=90
    )
    when = utc_now()
    assert send(bot, session_factory)
    with session_factory.begin() as db:
        item = db.query(Notification).filter_by(kind="joined").one()
        assert item.status == "pending" and item.available_at >= when + timedelta(seconds=90)
        assert db.query(Registration).one().status == "registered"
        assert item.last_error == "rate_limited"
    bot.send_message.side_effect = TimeoutError("sensitive")
    for attempt in range(1, MAX_ATTEMPTS + 1):
        assert send(bot, session_factory)
        with session_factory.begin() as db:
            item = db.query(Notification).filter_by(kind="confirmed").one()
            assert item.status == ("failed" if attempt == MAX_ATTEMPTS else "pending")
            assert item.attempts == attempt and item.last_error == "temporary"
            item.available_at = utc_now()
    assert not send(bot, session_factory)
    assert "sensitive" not in caplog.text


@pytest.mark.parametrize("forbidden", [True, False])
def test_permission_denied_and_operator_access(game, session_factory, client, forbidden):
    assert client.patch(game + "/status", headers=auth(101), json={"status": "cancelled"}).status_code == 200
    bot = AsyncMock()
    if forbidden:
        bot.send_message.side_effect = TelegramForbiddenError(
            method=SendMessage(chat_id=102, text="x"), message="blocked"
        )
    else:
        assert client.post("/api/me/telegram-access", headers=auth(102), json={"allowed": False}).status_code == 200
    assert send(bot, session_factory)
    assert not send(bot, session_factory)
    assert bot.send_message.await_count == int(forbidden)
    assert client.get(QUEUE, headers=auth(101)).status_code == 403
    (row,) = client.get(QUEUE, headers=ADMIN_HEADERS).json()
    assert row["status"] == "failed" and row["kind"] == "game_cancelled" and "telegram_id" not in row
    with session_factory() as db:
        assert not db.get(TelegramAccess, row["user_id"]).allowed
    enable_delivery(102, session_factory)
    with session_factory() as db:
        assert db.get(TelegramAccess, row["user_id"]).allowed


def test_change_cancel_and_retry_are_idempotent(game, client, session_factory):
    moved = utc_now() + timedelta(days=4)
    for _ in range(2):
        result = client.patch(game, headers=auth(101), json={"starts_at": moved.isoformat()})
        assert result.status_code == 200, result.text
    with session_factory() as db:
        reminder = db.query(Notification).filter_by(status="pending", kind="reminder_24").one()
        assert reminder.available_at == moved - timedelta(days=1)
        assert db.query(Notification).filter_by(kind="changed").count() == 1
    for _ in range(2):
        assert client.patch(game + "/status", headers=auth(101), json={"status": "cancelled"}).status_code == 200
    with session_factory() as db:
        assert db.query(Notification).filter_by(status="pending").one().kind == "game_cancelled"
    bot = AsyncMock()
    assert send(bot, session_factory)
    assert not send(bot, session_factory)
    assert bot.send_message.await_args.args[0] == 102
    assert "отменена" in bot.send_message.await_args.args[1]
    assert client.get(QUEUE, headers=ADMIN_HEADERS).json() == []


def test_leave_and_rejoin(game, client, session_factory):
    path = game + "/registrations"
    assert client.delete(path, headers=auth(102)).status_code == 200
    with session_factory() as db:
        assert not db.query(Notification).filter_by(status="pending", kind="reminder_24").count()
    assert client.post(path, headers=auth(102)).status_code == 201
    assert client.post(path, headers=auth(102)).status_code == 409
    with session_factory.begin() as db:
        assert db.query(Notification).filter_by(status="pending").count() == 3
        reminder = db.query(Notification).filter_by(status="pending", kind="reminder_24").one()
        reminder.available_at = utc_now()
    bot = AsyncMock()
    for _ in range(3):
        assert send(bot, session_factory)
    assert not send(bot, session_factory)
    last = bot.send_message.await_args
    assert last.args[0] == 102 and "МСК" in last.args[1] and "Напоминание" in last.args[1]
    assert (
        last.kwargs["reply_markup"].inline_keyboard[0][0].web_app.url.endswith("?pilot=1&game=" + game.split("/")[-1])
    )


def test_start_parameter():
    assert start_game("g42_rudn") == 42 and start_game("game_23") == 23
    assert start_game("g0") == start_game("https://example.com") == start_game(None) is None


def test_moved_game_notifies_only_current_players(game, client, session_factory):
    path = game + "/registrations"
    assert client.post(path, headers=auth(103)).status_code == 201
    assert client.delete(path, headers=auth(103)).status_code == 200
    moved = (utc_now() + timedelta(days=5)).replace(hour=12, minute=30)
    assert (
        client.patch(game, headers=auth(101), json={"starts_at": moved.isoformat(), "venue": "Новый зал"}).status_code
        == 200
    )
    bot = AsyncMock()
    while send(bot, session_factory):
        pass
    changes = [call.args for call in bot.send_message.await_args_list if "изменились" in call.args[1]]
    assert len(changes) == 1
    recipient, text = changes[0]
    assert recipient == 102 and "Новый зал" in text and "15:30 МСК" in text


def test_outbox_rollback(game, session_factory):
    from app.game_state import lock_game, transition_game

    with session_factory() as db:
        item = lock_game(db, int(game.rsplit("/", 1)[1]))
        transition_game(db, item, "cancelled", item.creator_user_id)
        db.flush()
        assert db.query(Notification).filter_by(kind="game_cancelled").count() == 1
        db.rollback()
    with session_factory() as db:
        assert db.query(Notification).filter_by(kind="game_cancelled").count() == 0
        assert db.query(Notification).filter_by(status="pending").count() == 3
        assert db.query(Registration).one().status == "registered"
