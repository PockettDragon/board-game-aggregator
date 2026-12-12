from datetime import timedelta
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from sqlalchemy import update
from sqlalchemy.orm import Session

from .config import settings
from .models import Game, GameEdit, GameTransition, Notification, Registration, TelegramAccess, User, utc_now


def keyboard(game_id: int | None = None) -> InlineKeyboardMarkup:
    url = settings.webapp_url
    if game_id:
        parts = urlsplit(url)
        params = dict(parse_qsl(parts.query))
        params["game"] = str(game_id)
        url = urlunsplit(parts._replace(query=urlencode(params)))
    button = InlineKeyboardButton(text="Открыть встречу" if game_id else "Открыть TableUp", web_app=WebAppInfo(url=url))
    return InlineKeyboardMarkup(inline_keyboard=[[button]])


def save_access(db: Session, user_id: int, allowed: bool):
    db.merge(TelegramAccess(user_id=user_id, allowed=allowed))


def _enqueue(db: Session, game: Game, reg: Registration, event: str, kind: str, *, owner: bool = False):
    due = utc_now()
    if kind == "reminder_24":
        due = game.starts_at - timedelta(hours=24)
        if due <= utc_now():
            return
    db.add(
        Notification(
            game_id=game.id,
            registration=reg,
            user_id=game.creator_user_id if owner else reg.user_id,
            kind=kind,
            available_at=due,
            dedup_key=f"{event}:{reg.id}:{kind}",
        )
    )


def _invalidate(db: Session, reg: Registration, kinds: tuple[str, ...] | None = None):
    stale = update(Notification).where(
        Notification.registration_id == reg.id, Notification.status.in_(("pending", "failed", "sending"))
    )
    if kinds:
        stale = stale.where(Notification.kind.in_(kinds))
    db.execute(stale.values(status="skipped", last_error="superseded"))


def enqueue_registration(db: Session, game: Game, reg: Registration):
    # The caller holds the game lock and records only actual transitions.
    db.flush()
    transition = (
        db.query(GameTransition.id).filter_by(registration_id=reg.id).order_by(GameTransition.id.desc()).first()
    )
    event = f"transition:{transition.id}"
    _invalidate(db, reg)
    if reg.status == "registered":
        _enqueue(db, game, reg, event, "joined", owner=True)
        _enqueue(db, game, reg, event, "confirmed")
        _enqueue(db, game, reg, event, "reminder_24")
    elif reg.status == "cancelled":
        if game.status == "cancelled":
            _enqueue(db, game, reg, event, "game_cancelled")
        else:
            _enqueue(db, game, reg, event, "left", owner=True)
            _enqueue(db, game, reg, event, "withdrawn")


def enqueue_change(db: Session, game: Game):
    db.flush()
    edit = db.query(GameEdit).filter_by(game_id=game.id).order_by(GameEdit.id.desc()).first()
    event = f"edit:{edit.id}"
    for reg in game.active_registrations:
        _invalidate(db, reg, ("changed",))
        _enqueue(db, game, reg, event, "changed")
        if "starts_at" in edit.after:
            _invalidate(db, reg, ("reminder_24",))
            _enqueue(db, game, reg, event, "reminder_24")


def message_for(db: Session, item: Notification) -> tuple[int, str, int | None] | None:
    if item.status != "sending":
        return None
    recipient = db.get(User, item.user_id)
    if not recipient or recipient.blocked or not recipient.telegram_id or recipient.telegram_id < 0:
        return None
    reg = item.registration
    game = reg.game
    if item.kind == "game_cancelled":
        if game.status != "cancelled" or reg.status != "cancelled" or reg.user_id != recipient.id:
            return None
        title = f"Встреча №{game.id}" if game.moderated else f"Встреча «{game.title}»"
        return recipient.telegram_id, f"{title} отменена. Приходить не нужно.", None if game.moderated else game.id
    if game.status != "published" or game.moderated or game.starts_at <= utc_now():
        return None
    leaving = item.kind in ("left", "withdrawn")
    if reg.status != ("cancelled" if leaving else "registered"):
        return None
    headings = {
        "confirmed": "Вы записаны",
        "withdrawn": "Ваша запись отменена",
        "changed": "Условия встречи изменились. Проверьте актуальные данные",
        "reminder_24": "Напоминание о встрече",
    }
    if item.kind in ("joined", "left"):
        if not recipient.organizer_approved or recipient.id != game.creator_user_id:
            return None
        heading = ("Новая запись" if item.kind == "joined" else "Отмена записи") + f": {reg.user.display_name}"
    else:
        if reg.user_id != recipient.id:
            return None
        heading = headings[item.kind]
    when = game.starts_at.astimezone(ZoneInfo("Europe/Moscow")).strftime("%d.%m.%Y %H:%M МСК")
    return (
        recipient.telegram_id,
        f"{heading}\n{game.title}\n{when}\n{game.city}, {game.venue}\nСтоимость: {game.price:g} ₽",
        game.id,
    )
