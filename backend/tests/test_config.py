import pytest
from pydantic import ValidationError

from app.config import Settings


def make(**overrides) -> Settings:
    return Settings(_env_file=None, **overrides)


def test_defaults_are_fail_closed():
    with pytest.raises(ValidationError, match="BOT_TOKEN"):
        make(app_env="production", dev_auth_enabled=False, bot_token="")


def test_production_rejects_dev_auth():
    with pytest.raises(ValidationError, match="DEV_AUTH_ENABLED"):
        make(app_env="production", dev_auth_enabled=True, bot_token="123:abc")


def test_production_rejects_short_admin_token():
    with pytest.raises(ValidationError, match="ADMIN_TOKEN"):
        make(app_env="production", dev_auth_enabled=False, bot_token="123:abc", admin_token="short")


def test_valid_production_settings():
    config = make(
        app_env="production",
        dev_auth_enabled=False,
        bot_token="123:abc",
        admin_token="x" * 32,
        webapp_url="https://tableup.example/mini-app",
        cors_origins="https://tableup.example",
        rules_version="pilot-1",
        rules_url="https://tableup.example/rules",
        privacy_url="https://tableup.example/privacy",
        complaints_url="https://tableup.example/report",
    )
    assert config.is_production
    assert config.seed_demo_data is False


def test_development_allows_dev_auth_without_token():
    config = make(app_env="development", dev_auth_enabled=True, bot_token="")
    assert not config.is_production


def test_default_environment_is_production_and_dev_auth_off():
    assert Settings.model_fields["app_env"].default == "production"
    assert Settings.model_fields["dev_auth_enabled"].default is False
    assert Settings.model_fields["seed_demo_data"].default is False


def test_cors_origins_are_split():
    config = make(app_env="development", cors_origins=" http://a.test , http://b.test ,")
    assert config.allowed_origins == ["http://a.test", "http://b.test"]


def test_production_requires_admin_token():
    with pytest.raises(ValidationError, match="ADMIN_TOKEN"):
        make(app_env="production", dev_auth_enabled=False, bot_token="123:abc", admin_token="")


def test_strict_environment_rejects_typo():
    with pytest.raises(ValidationError, match="app_env"):
        make(app_env="prodution")


def test_production_rejects_demo_data():
    with pytest.raises(ValidationError, match="SEED_DEMO_DATA"):
        make(app_env="production", seed_demo_data=True)


@pytest.mark.parametrize("origin", ["*", "https://tableup.example/path", "http://tableup.example"])
def test_production_rejects_unsafe_origins(origin):
    with pytest.raises(ValidationError, match="CORS_ORIGINS"):
        make(app_env="production", cors_origins=origin)


def test_separate_consent_configuration_requires_version_and_document():
    with pytest.raises(ValidationError, match="CONSENT_VERSION"):
        make(app_env="development", consent_url="https://tableup.example/consent")
