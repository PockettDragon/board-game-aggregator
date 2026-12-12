import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .models import User
from .request_limits import (
    DENIED_RATE,
    GAME_WRITE_RATE,
    MAX_AUTH_HEADER_LENGTH,
    OPERATOR_RATE,
    USER_RATE,
    client_address,
    rates,
)

MAX_TELEGRAM_ID = (1 << 52) - 1
GAME_WRITE_ROUTES = {
    ("POST", "/api/games"),
    ("POST", "/api/games/{game_id}/registrations"),
    ("DELETE", "/api/games/{game_id}/registrations"),
}


def validate_telegram_init_data(init_data: str, bot_token: str, max_age: int) -> dict:
    if not init_data or not bot_token or len(init_data) > MAX_AUTH_HEADER_LENGTH:
        raise ValueError("Отсутствуют или некорректны данные Telegram")
    try:
        pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True, max_num_fields=24)
    except ValueError as exc:
        raise ValueError("Некорректный формат Telegram Init Data") from exc
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("Некорректный формат Telegram Init Data")
    received_hash = values.pop("hash", "")
    if not received_hash:
        raise ValueError("В Init Data отсутствует подпись")
    data_check_string = "\n".join(f"{key}={value}" for key, value in sorted(values.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    calculated_hash = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calculated_hash.encode(), received_hash.encode()):
        raise ValueError("Неверная подпись Telegram Init Data")
    try:
        auth_date = int(values["auth_date"])
        telegram_user = json.loads(values["user"])
        telegram_id = telegram_user["id"]
        if type(telegram_id) is not int or not 1 <= telegram_id <= MAX_TELEGRAM_ID:
            raise ValueError
    except (KeyError, ValueError, TypeError) as exc:
        raise ValueError("Некорректные данные пользователя Telegram") from exc
    age = int(time.time()) - auth_date
    if age > max_age or age < -60:
        raise ValueError("Срок действия Telegram Init Data истёк")
    return {"telegram_id": telegram_id, "user": telegram_user}


def get_authenticated_user(
    request: Request,
    db: Session = Depends(get_db),
    telegram_init_data: str | None = Header(default=None, alias="X-Telegram-Init-Data"),
    dev_user_id: str | None = Header(default=None, alias="X-Dev-User-Id"),
) -> User:
    try:
        if telegram_init_data is not None:
            telegram_id = validate_telegram_init_data(
                telegram_init_data, settings.bot_token, settings.telegram_auth_max_age
            )["telegram_id"]
        elif dev_user_id and not settings.is_production and settings.dev_auth_enabled:
            telegram_id = int(dev_user_id) if len(dev_user_id) <= 17 else 0
            if not telegram_id or abs(telegram_id) > MAX_TELEGRAM_ID:
                raise ValueError("Некорректный тестовый ID")
        else:
            raise ValueError("Требуется авторизация через Telegram")
    except ValueError as exc:
        rates.check("denied-auth", client_address(request), DENIED_RATE)
        raise HTTPException(401, "Требуется действительная авторизация через Telegram") from exc

    rates.check("auth", str(telegram_id), USER_RATE)
    route = request.scope.get("route")
    action = (request.method, getattr(route, "path", ""))
    if action in GAME_WRITE_ROUTES:
        rates.check(" ".join(action), str(telegram_id), GAME_WRITE_RATE)
    user = db.query(User).filter(User.telegram_id == telegram_id).first()
    if user is None:
        user = User(telegram_id=telegram_id)
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            user = db.query(User).filter(User.telegram_id == telegram_id).first()
            if user is None:
                raise
        else:
            db.refresh(user)
    return user


def get_current_user(user: User = Depends(get_authenticated_user)) -> User:
    if user.blocked:
        raise HTTPException(403, "Доступ к участию в пилоте ограничен")
    return user


def lock_user(db: Session, user_id: int) -> User:
    # Use the same write-first transaction pattern as lock_game on SQLite.
    result = db.execute(update(User).where(User.id == user_id).values(blocked=User.blocked))
    if result.rowcount != 1:
        raise HTTPException(404, "Аккаунт не найден")
    return db.query(User).filter(User.id == user_id).populate_existing().one()


def lock_current_user(db: Session, current_user: User) -> User:
    telegram_id = current_user.telegram_id
    user = lock_user(db, current_user.id)
    if user.telegram_id is None or user.telegram_id != telegram_id or user.blocked:
        raise HTTPException(403, "Доступ к участию в пилоте ограничен")
    return user


def require_organizer(user: User) -> None:
    if not user.organizer_approved:
        raise HTTPException(403, "Публикация доступна одобренным организаторам")


def require_rules(user: User) -> None:
    if (settings.rules_version and user.rules_version != settings.rules_version) or (
        settings.consent_version and user.consent_version != settings.consent_version
    ):
        raise HTTPException(403, "Перед продолжением откройте «Правила и данные» в профиле")


def require_admin(request: Request, admin_token: str | None = Header(default=None, alias="X-Admin-Token")) -> None:
    if (
        not settings.admin_token
        or not admin_token
        or len(admin_token) > MAX_AUTH_HEADER_LENGTH
        or not hmac.compare_digest(settings.admin_token.encode(), admin_token.encode())
    ):
        rates.check("denied-admin", client_address(request), DENIED_RATE)
        raise HTTPException(403, "Недостаточно прав")
    rates.check("operator", "shared-token", OPERATOR_RATE)
