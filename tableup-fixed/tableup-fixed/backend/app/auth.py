import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .models import User


def validate_telegram_init_data(init_data: str, bot_token: str, max_age: int) -> dict:
    if not init_data or not bot_token:
        raise ValueError("Отсутствуют данные Telegram или токен бота")
    try:
        values = dict(parse_qsl(init_data, keep_blank_values=True, strict_parsing=True))
    except ValueError as exc:
        raise ValueError("Некорректный формат Telegram Init Data") from exc
    received_hash = values.pop("hash", None)
    if not received_hash:
        raise ValueError("В Init Data отсутствует подпись")
    data_check_string = "\n".join(f"{key}={value}" for key, value in sorted(values.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    calculated_hash = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calculated_hash, received_hash):
        raise ValueError("Неверная подпись Telegram Init Data")
    try:
        auth_date = int(values["auth_date"])
        telegram_user = json.loads(values["user"])
        telegram_id = int(telegram_user["id"])
    except (KeyError, ValueError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError("Некорректные данные пользователя Telegram") from exc
    age = int(time.time()) - auth_date
    if age > max_age or age < -60:
        raise ValueError("Срок действия Telegram Init Data истёк")
    return {"telegram_id": telegram_id, "user": telegram_user}


def get_current_user(
    db: Session = Depends(get_db),
    telegram_init_data: str | None = Header(default=None, alias="X-Telegram-Init-Data"),
    dev_user_id: str | None = Header(default=None, alias="X-Dev-User-Id"),
) -> User:
    if telegram_init_data:
        try:
            identity = validate_telegram_init_data(
                telegram_init_data, settings.bot_token, settings.telegram_auth_max_age
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
        telegram_user = identity["user"]
        defaults = {"display_name": (telegram_user.get("first_name") or "Игрок")[:80], "city": "Москва"}
    elif dev_user_id and not settings.is_production and settings.dev_auth_enabled:
        try:
            identity = {"telegram_id": int(dev_user_id)}
        except ValueError as exc:
            raise HTTPException(status_code=401, detail="Некорректный тестовый ID") from exc
        defaults = {"display_name": f"Игрок {identity['telegram_id']}"[:80], "city": "Москва"}
    else:
        raise HTTPException(status_code=401, detail="Требуется авторизация через Telegram")
    user = db.query(User).filter(User.telegram_id == identity["telegram_id"]).first()
    if user is None:
        user = User(telegram_id=identity["telegram_id"], **defaults)
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def require_admin(admin_token: str | None = Header(default=None, alias="X-Admin-Token")) -> None:
    if not settings.admin_token or not admin_token:
        raise HTTPException(status_code=403, detail="Административный доступ не настроен")
    if not hmac.compare_digest(settings.admin_token, admin_token):
        raise HTTPException(status_code=403, detail="Недостаточно прав")
