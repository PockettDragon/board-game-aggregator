import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl, urlencode

import pytest

from app.auth import validate_telegram_init_data

from .conftest import auth

TOKEN = "123456:example-bot-token"


def signed_init_data(token: str, auth_date: int, user_id: int = 987654) -> str:
    fields = {
        "auth_date": str(auth_date),
        "user": json.dumps({"id": user_id, "first_name": "Тест"}, ensure_ascii=False, separators=(",", ":")),
    }
    check = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    signature = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode({**fields, "hash": signature})


def test_telegram_init_data_signature_is_validated():
    result = validate_telegram_init_data(signed_init_data(TOKEN, int(time.time())), TOKEN, 300)
    assert result["telegram_id"] == 987654
    assert result["user"]["first_name"] == "Тест"


def test_forged_telegram_init_data_is_rejected():
    params = dict(parse_qsl(signed_init_data(TOKEN, int(time.time()))))
    params["user"] = json.dumps({"id": 111111, "first_name": "Подмена"}, ensure_ascii=False)
    with pytest.raises(ValueError, match="подпись"):
        validate_telegram_init_data(urlencode(params), TOKEN, 300)


def test_signature_made_with_another_token_is_rejected():
    with pytest.raises(ValueError, match="подпись"):
        validate_telegram_init_data(signed_init_data("999:other", int(time.time())), TOKEN, 300)


def test_expired_telegram_init_data_is_rejected():
    with pytest.raises(ValueError, match="истёк"):
        validate_telegram_init_data(signed_init_data(TOKEN, int(time.time()) - 600), TOKEN, 60)


def test_init_data_from_the_future_is_rejected():
    with pytest.raises(ValueError, match="истёк"):
        validate_telegram_init_data(signed_init_data(TOKEN, int(time.time()) + 3600), TOKEN, 300)


def test_missing_hash_or_token_is_rejected():
    with pytest.raises(ValueError):
        validate_telegram_init_data("auth_date=1&user=%7B%7D", TOKEN, 300)
    with pytest.raises(ValueError):
        validate_telegram_init_data(signed_init_data(TOKEN, int(time.time())), "", 300)


def test_valid_init_data_authenticates_over_http(client, monkeypatch):
    monkeypatch.setattr("app.auth.settings.bot_token", TOKEN)
    headers = {"X-Telegram-Init-Data": signed_init_data(TOKEN, int(time.time()), user_id=777)}
    response = client.get("/api/me", headers=headers)
    assert response.status_code == 200
    assert response.json()["telegram_id"] == 777
    assert response.json()["display_name"] == "Игрок"


def test_expired_init_data_returns_401_over_http(client, monkeypatch):
    monkeypatch.setattr("app.auth.settings.bot_token", TOKEN)
    monkeypatch.setattr("app.auth.settings.telegram_auth_max_age", 60)
    headers = {"X-Telegram-Init-Data": signed_init_data(TOKEN, int(time.time()) - 600)}
    response = client.get("/api/me", headers=headers)
    assert response.status_code == 401


def test_dev_header_is_rejected_in_production(client, monkeypatch):
    monkeypatch.setattr("app.auth.settings.app_env", "production")
    assert client.get("/api/me", headers=auth(1)).status_code == 401


def test_dev_header_is_rejected_when_dev_auth_disabled(client, monkeypatch):
    monkeypatch.setattr("app.auth.settings.dev_auth_enabled", False)
    assert client.get("/api/me", headers=auth(1)).status_code == 401


def test_invalid_dev_user_id_is_rejected(client):
    assert client.get("/api/me", headers={"X-Dev-User-Id": "abc"}).status_code == 401
