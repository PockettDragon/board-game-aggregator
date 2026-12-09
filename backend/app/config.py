from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_ADMIN_TOKEN_LENGTH = 16


class Settings(BaseSettings):
    """Настройки приложения.

    Значения по умолчанию безопасны: без явной настройки приложение работает как production,
    dev-авторизация выключена, демо-данные не создаются. Для локальной разработки скопируйте
    `.env.example` в `backend/.env` (там включён APP_ENV=development).
    """

    app_env: str = "production"
    database_url: str = "sqlite:///./tableup.db"
    dev_auth_enabled: bool = False
    seed_demo_data: bool = False
    auto_migrate: bool = True
    telegram_auth_max_age: int = 86400
    bot_token: str = ""
    admin_token: str = ""
    webapp_url: str = ""
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def check_production_safety(self) -> "Settings":
        if not self.is_production:
            return self
        problems = []
        if self.dev_auth_enabled:
            problems.append("DEV_AUTH_ENABLED должен быть false")
        if not self.bot_token:
            problems.append("BOT_TOKEN обязателен для проверки Telegram Init Data")
        if not self.admin_token:
            problems.append("ADMIN_TOKEN обязателен для защиты административных API")
        elif len(self.admin_token) < MIN_ADMIN_TOKEN_LENGTH:
            problems.append(f"ADMIN_TOKEN должен быть не короче {MIN_ADMIN_TOKEN_LENGTH} символов")
        if problems:
            raise ValueError(
                "Небезопасная конфигурация production: "
                + "; ".join(problems)
                + ". Для локальной разработки задайте APP_ENV=development (см. .env.example)."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
