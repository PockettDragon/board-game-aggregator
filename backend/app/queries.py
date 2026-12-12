from datetime import UTC, datetime

from sqlalchemy import ColumnElement, func
from sqlalchemy.orm import InstrumentedAttribute, Session

from .models import Game


def contains(column: InstrumentedAttribute[str], value: str) -> ColumnElement[bool]:
    """Регистронезависимый поиск подстроки; спецсимволы LIKE (% и _) в запросе экранируются."""
    escaped = value.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return column.ilike(f"%{escaped}%", escape="\\")


def upcoming_game_counts(db: Session) -> dict[int, int]:
    """Число предстоящих игр по клубам одним сгруппированным запросом (без N+1)."""
    rows = (
        db.query(Game.club_id, func.count(Game.id))
        .filter(Game.club_id.is_not(None), Game.status == "published", Game.starts_at > datetime.now(UTC))
        .group_by(Game.club_id)
        .all()
    )
    return {club_id: count for club_id, count in rows}
