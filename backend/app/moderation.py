from fastapi import HTTPException
from sqlalchemy.orm import Session

from .models import Game, OperatorAudit, Registration, User, utc_now
from .schemas import AttendanceUpdate, ParticipantOut


def record_operator_action(db: Session, action: str, target_type: str, target_id: int | None = None) -> None:
    db.add(OperatorAudit(action=action, target_type=target_type, target_id=target_id))


def list_participants(db: Session, game: Game) -> list[ParticipantOut]:
    rows = (
        db.query(Registration, User.display_name)
        .join(User, Registration.user_id == User.id)
        .filter(Registration.game_id == game.id)
        .order_by(Registration.id)
    )
    return [
        ParticipantOut(user_id=registration.user_id, display_name=display_name, status=registration.status)
        for registration, display_name in rows
    ]


def attendee_for_update(game: Game, user_id: int, payload: AttendanceUpdate) -> Registration:
    if game.moderated or game.status == "cancelled" or game.starts_at > utc_now():
        raise HTTPException(409, "Отметка доступна с начала встречи")
    registration = next((item for item in game.registrations if item.user_id == user_id), None)
    if registration is None:
        raise HTTPException(404, "Запись не найдена")
    if registration.status == "cancelled" and payload.status != "cancelled":
        raise HTTPException(409, "Результат записи уже зафиксирован")
    return registration
