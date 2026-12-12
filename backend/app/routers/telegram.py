from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, StrictBool
from sqlalchemy.orm import Session

from ..auth import get_current_user, lock_current_user, require_admin
from ..database import get_db
from ..models import Notification, User, utc_now
from ..moderation import record_operator_action
from ..notifications import save_access
from ..pagination import PaginationDep

router = APIRouter(tags=["telegram"])


class TelegramPermission(BaseModel):
    allowed: StrictBool


class DeliveryProblem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    game_id: int
    registration_id: int
    user_id: int
    kind: str
    status: str
    attempts: int
    last_error: str | None
    created_at: datetime
    available_at: datetime


@router.post("/api/me/telegram-access")
def telegram_access(
    payload: TelegramPermission, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> TelegramPermission:
    user = lock_current_user(db, current_user)
    save_access(db, user.id, payload.allowed)
    db.commit()
    return payload


@router.get("/api/admin/notifications/undelivered", dependencies=[Depends(require_admin)])
def undelivered(page: PaginationDep, db: Session = Depends(get_db)) -> list[DeliveryProblem]:
    rows = (
        db.query(Notification)
        .join(User, User.id == Notification.user_id)
        .filter(
            User.telegram_id.is_not(None),
            User.blocked.is_(False),
            Notification.kind.in_(("changed", "game_cancelled")),
            Notification.status.in_(("pending", "sending", "failed")),
            Notification.created_at <= utc_now(),
        )
        .order_by(Notification.created_at, Notification.id)
        .limit(page.limit)
        .offset(page.offset)
    )
    result = [DeliveryProblem.model_validate(row) for row in rows]
    record_operator_action(db, "delivery_listed", "notification")
    db.commit()
    return result
