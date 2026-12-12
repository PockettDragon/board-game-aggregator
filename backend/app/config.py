from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .links import secure_link

MIN_ADMIN_TOKEN_LENGTH = 16


class Settings(BaseSettings):
    app_env: Literal["production", "development", "test"] = "production"
    database_url: str = "sqlite:///./tableup.db"
    dev_auth_enabled: bool = False
    seed_demo_data: bool = False
    auto_migrate: bool = True
    telegram_auth_max_age: int = Field(default=86400, ge=1, le=86400)
    bot_token: str = ""
    admin_token: str = ""
    webapp_url: str = ""
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    player_search_enabled: bool = False
    rules_version: str = Field(default="", max_length=50)
    rules_url: str = Field(default="", max_length=300)
    privacy_url: str = Field(default="", max_length=300)
    complaints_url: str = Field(default="", max_length=300)
    consent_version: str = Field(default="", max_length=50)
    consent_url: str = Field(default="", max_length=300)

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", hide_input_in_errors=True
    )

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def check_configuration(self) -> "Settings":
        problems = []
        origins = (
            self.allowed_origins
            if self.is_production
            else [
                origin.replace("http://", "https://", 1) if origin.startswith("http://") else origin
                for origin in self.allowed_origins
            ]
        )
        if any(not secure_link(origin, origin=True) for origin in origins):
            problems.append("CORS_ORIGINS должен содержать точные origin без пути и wildcard")
        for name in ("rules_url", "privacy_url", "complaints_url", "consent_url"):
            value = getattr(self, name)
            if value and not secure_link(value):
                problems.append(f"{name.upper()} должен быть HTTPS-адресом")
        self.rules_version = self.rules_version.strip()
        self.consent_version = self.consent_version.strip()
        if bool(self.consent_version) != bool(self.consent_url):
            problems.append("CONSENT_VERSION и CONSENT_URL необходимо указать вместе")
        if self.is_production:
            if self.dev_auth_enabled:
                problems.append("DEV_AUTH_ENABLED должен быть false")
            if self.seed_demo_data:
                problems.append("SEED_DEMO_DATA должен быть false")
            if not self.bot_token.strip():
                problems.append("BOT_TOKEN обязателен для проверки Telegram Init Data")
            if len(self.admin_token.strip()) < MIN_ADMIN_TOKEN_LENGTH:
                problems.append(f"ADMIN_TOKEN обязателен и должен быть не короче {MIN_ADMIN_TOKEN_LENGTH} символов")
            if not secure_link(self.webapp_url):
                problems.append("WEBAPP_URL должен быть HTTPS-адресом")
            else:
                webapp = urlsplit(self.webapp_url)
                if f"{webapp.scheme}://{webapp.netloc}" not in self.allowed_origins:
                    problems.append("CORS_ORIGINS должен включать origin WEBAPP_URL")
            if not all((self.rules_version, self.rules_url, self.privacy_url, self.complaints_url)):
                problems.append("RULES_VERSION, RULES_URL, PRIVACY_URL и COMPLAINTS_URL обязательны для пилота")
        if problems:
            raise ValueError(". ".join(problems))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
