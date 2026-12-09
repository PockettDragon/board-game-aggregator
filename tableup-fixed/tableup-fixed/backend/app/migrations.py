from pathlib import Path

from alembic.config import Config

from alembic import command

from .config import settings

BACKEND_DIR = Path(__file__).resolve().parent.parent


def alembic_config(database_url: str | None = None) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    # '%' нужно экранировать: ConfigParser применяет интерполяцию.
    config.set_main_option("sqlalchemy.url", (database_url or settings.database_url).replace("%", "%%"))
    return config


def run_migrations() -> None:
    command.upgrade(alembic_config(), "head")
