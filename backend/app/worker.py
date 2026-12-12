"""Run one or more standalone delivery processes with python -m app.worker."""

import asyncio
import logging
from datetime import timedelta

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter, TelegramUnauthorizedError
from sqlalchemy import select, update

from .auth import lock_user
from .config import settings
from .database import SessionLocal
from .links import secure_link
from .models import Notification, TelegramAccess, utc_now
from .notifications import keyboard, message_for, save_access

MAX_ATTEMPTS = 5
LEASE = timedelta(minutes=2)
logger = logging.getLogger(__name__)


def claim(factory):
    now = utc_now()
    due = (Notification.status.in_(("pending", "sending"))) & (Notification.available_at <= now)
    with factory.begin() as db:
        target = select(Notification.id).where(due).order_by(Notification.available_at, Notification.id).limit(1)
        claimed = db.execute(
            update(Notification)
            .where(Notification.id == target.scalar_subquery(), due)
            .values(status="sending", available_at=now + LEASE, attempts=Notification.attempts + 1)
            .returning(Notification.id, Notification.attempts)
            .execution_options(synchronize_session=False)
        ).first()
        return claimed


async def deliver_one(bot: Bot, factory=SessionLocal) -> bool:
    claimed = claim(factory)
    if not claimed:
        return False
    item_id, attempt = claimed
    with factory() as db:
        item = db.get(Notification, item_id)
        payload = message_for(db, item) if item else None
        access = db.get(TelegramAccess, item.user_id) if item else None
        denied = access is not None and not access.allowed
        user_id = item.user_id if item else None
    error = None
    delay = 0
    if attempt > MAX_ATTEMPTS:
        status, error = "failed", "lease_expired"
    elif payload is None:
        status = "skipped"
    elif denied:
        status, error = "failed", "permission_denied"
    else:
        chat_id, text, game_id = payload
        try:
            await asyncio.wait_for(
                bot.send_message(chat_id, text, reply_markup=keyboard(game_id), disable_web_page_preview=True),
                timeout=20,
            )
            status = "sent"
        except (TelegramForbiddenError, TelegramBadRequest, TelegramUnauthorizedError) as exc:
            status, error = "failed", type(exc).__name__
        except Exception as exc:
            status = "pending" if attempt < MAX_ATTEMPTS else "failed"
            delay = 15 * 2 ** (attempt - 1)
            error = "temporary"
            if isinstance(exc, TelegramRetryAfter):
                delay = max(delay, exc.retry_after)
                error = "rate_limited"
    now = utc_now()
    with factory.begin() as db:
        if error == "TelegramForbiddenError":
            lock_user(db, user_id)
            save_access(db, user_id, False)
        db.execute(
            update(Notification)
            .where(Notification.id == item_id, Notification.status == "sending", Notification.attempts == attempt)
            .values(
                status=status,
                last_error=error,
                available_at=now + timedelta(seconds=delay),
                sent_at=now if status == "sent" else None,
            )
        )
    if error:
        logger.warning("Notification %s: %s (%s)", item_id, status, error)
    return True


async def main():
    if not settings.bot_token or not secure_link(settings.webapp_url) or settings.dev_auth_enabled:
        raise SystemExit("Нужны BOT_TOKEN, HTTPS WEBAPP_URL и отключённая dev-авторизация")
    try:
        async with Bot(settings.bot_token) as bot:
            while True:
                await asyncio.sleep(0.1 if await deliver_one(bot) else 2)
    except Exception:
        raise SystemExit("Ошибка процесса доставки. Проверьте подключение, миграции и настройки.") from None


if __name__ == "__main__":
    asyncio.run(main())
