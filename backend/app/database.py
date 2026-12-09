from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings

is_sqlite = settings.database_url.startswith("sqlite")
connect_args = {"check_same_thread": False} if is_sqlite else {}
engine = create_engine(settings.database_url, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def configure_sqlite_connection(dbapi_connection, _record) -> None:
    """Настройки каждого SQLite-соединения.

    * Внешние ключи (и ON DELETE) работают только после PRAGMA foreign_keys.
    * Встроенный lower() в SQLite понимает только ASCII, из-за чего ILIKE не находил бы «Казань» по «каз».
      Подменяем его Unicode-совместимым.
    """
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()
    dbapi_connection.create_function("lower", 1, lambda value: value.lower() if isinstance(value, str) else value)


def register_sqlite_pragmas(target: Engine) -> None:
    if target.dialect.name == "sqlite":
        event.listen(target, "connect", configure_sqlite_connection)


register_sqlite_pragmas(engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
