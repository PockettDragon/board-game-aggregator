from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import delete, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..auth import get_authenticated_user, get_current_user, lock_current_user, lock_user, require_admin
from ..config import settings
from ..database import get_db
from ..game_state import lock_game, transition_game, transition_registration
from ..models import Game, GameEdit, PilotEvent, PrivacyRequest, Registration, TelegramAccess, User, utc_now
from ..moderation import record_operator_action
from ..pagination import PaginationDep
from ..schemas import (
    OperatorPrivacyRequestOut,
    PolicyAcceptance,
    PolicyOut,
    PrivacyRequestIn,
    PrivacyRequestOut,
    ProfileOut,
)
from ..serializers import serialize_profile

router = APIRouter(prefix="/api", tags=["privacy"])
operator = APIRouter(prefix="/api/admin/privacy-requests", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/policy", response_model=PolicyOut)
def policy():
    return PolicyOut.model_validate(settings, from_attributes=True)


@router.put("/me/policy", response_model=ProfileOut)
def accept_policy(
    payload: PolicyAcceptance,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    current_user = lock_current_user(db, current_user)
    if (
        not settings.rules_version
        or payload.rules_version != settings.rules_version
        or payload.consent_version not in (None, settings.consent_version)
    ):
        raise HTTPException(409, "Версия документов изменилась. Откройте правила заново")
    if current_user.rules_version != payload.rules_version:
        current_user.rules_version = payload.rules_version
        current_user.rules_accepted_at = utc_now()
    if payload.consent_version and current_user.consent_version != payload.consent_version:
        current_user.consent_version = payload.consent_version
        current_user.consent_accepted_at = utc_now()
    db.commit()
    return serialize_profile(current_user)


@router.get("/me/privacy-requests", response_model=list[PrivacyRequestOut])
def own_requests(
    page: PaginationDep,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_authenticated_user),
):
    return (
        db.query(PrivacyRequest)
        .filter_by(user_id=current_user.id)
        .order_by(PrivacyRequest.id.desc())
        .limit(page.limit)
        .offset(page.offset)
        .all()
    )


@router.post("/me/privacy-requests", response_model=PrivacyRequestOut, status_code=201)
def request_privacy_action(
    payload: PrivacyRequestIn,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_authenticated_user),
):
    user = lock_user(db, current_user.id)
    if user.telegram_id is None:
        raise HTTPException(404, "Аккаунт не найден")
    pending = db.query(PrivacyRequest).filter_by(user_id=user.id, kind=payload.kind, completed_at=None)
    existing = pending.one_or_none()
    if existing is not None:
        response.status_code = 200
        return existing
    case = PrivacyRequest(user_id=user.id, kind=payload.kind)
    db.add(case)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = pending.one_or_none()
        if existing is None:
            raise
        response.status_code = 200
        return existing
    return case


@router.get("/me/privacy-requests/{request_id}/export")
def own_export(
    request_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_authenticated_user),
):
    request = db.query(PrivacyRequest).filter_by(id=request_id, user_id=current_user.id, kind="export").one_or_none()
    if request is None:
        raise HTTPException(404, "Запрос не найден")
    if request.completed_at is None:
        raise HTTPException(409, "Выгрузка ещё на проверке")
    return {
        "profile": serialize_profile(current_user),
        "events": [
            {"game_id": e.game_id, "channel": e.channel, "created_at": e.created_at}
            for e in db.query(PilotEvent).filter_by(user_id=current_user.id)
        ],
        "policy": {
            "rules_accepted_at": current_user.rules_accepted_at,
            "consent_accepted_at": current_user.consent_accepted_at,
        },
        "meetings": [
            {
                "id": game.id,
                "title": game.title,
                "description": game.description,
                "city": game.city,
                "entrance": game.entrance,
                "price_details": game.price_details,
                "language": game.language,
                "rpg_system": game.rpg_system,
                "participation_rules": game.participation_rules,
                "cancellation_reason": game.cancellation_reason,
                "duration_minutes": game.duration_minutes,
                "solo_welcome": game.solo_welcome,
                "venue": game.venue,
                "starts_at": game.starts_at,
                "status": game.status,
            }
            for game in sorted(current_user.games, key=lambda item: item.id)
        ],
        "registrations": [
            {"game_id": item.game_id, "status": item.status, "created_at": item.created_at}
            for item in sorted(current_user.registrations, key=lambda item: item.id)
        ],
    }


@operator.get("", response_model=list[OperatorPrivacyRequestOut])
def queue(page: PaginationDep, db: Session = Depends(get_db)):
    response = [
        OperatorPrivacyRequestOut.model_validate(case)
        for case in db.query(PrivacyRequest).order_by(PrivacyRequest.id.desc()).limit(page.limit).offset(page.offset)
    ]
    record_operator_action(db, "privacy_list", "privacy_request")
    db.commit()
    return response


def anonymize_account(db: Session, user: User) -> None:
    games = (
        db.query(Game.id)
        .outerjoin(Registration, (Registration.game_id == Game.id) & (Registration.user_id == user.id))
        .filter(
            or_(
                Game.creator_user_id == user.id,
                (Game.starts_at > utc_now()) & (Game.status == "published") & (Registration.status == "registered"),
            )
        )
        .order_by(Game.id)
    )
    for (game_id,) in games.all():
        game = lock_game(db, game_id)
        if game.creator_user_id == user.id:
            if game.status == "published" and game.starts_at > utc_now():
                transition_game(db, game, "cancelled", None)
            game.title = "Мероприятие"
            game.description = ""
            game.entrance = ""
            game.price_details = ""
            game.language = ""
            game.rpg_system = ""
            game.participation_rules = ""
            game.cancellation_reason = ""
            db.execute(delete(GameEdit).where(GameEdit.game_id == game.id))
            game.venue = ""
            game.city = ""
        elif game.status == "published" and game.starts_at > utc_now():
            placement = next((item for item in game.active_registrations if item.user_id == user.id), None)
            if placement is not None:
                transition_registration(db, game, placement, "cancelled", None)
    db.execute(delete(TelegramAccess).where(TelegramAccess.user_id == user.id))
    db.execute(delete(PilotEvent).where(PilotEvent.user_id == user.id))
    user.telegram_id = None
    user.display_name = "Удалённый профиль"
    user.city = ""
    user.interests = []
    user.experience = "Новичок"
    user.role = "player"
    user.master_specialization = ""
    user.master_bio = ""
    user.discoverable = False
    user.organizer_approved = False
    user.blocked = True
    user.organizer_contact = ""
    user.rules_version = None
    user.rules_accepted_at = None
    user.consent_version = None
    user.consent_accepted_at = None


@operator.post("/{request_id}/complete", response_model=OperatorPrivacyRequestOut)
def complete_request(request_id: int, db: Session = Depends(get_db)):
    case_stub = db.get(PrivacyRequest, request_id)
    if case_stub is None:
        raise HTTPException(404, "Запрос не найден")
    user = lock_user(db, case_stub.user_id)
    case = db.query(PrivacyRequest).filter_by(id=request_id).populate_existing().one_or_none()
    if case is None:
        raise HTTPException(404, "Запрос не найден")
    if case.completed_at is not None:
        return case
    if user.telegram_id is None:
        raise HTTPException(409, "Аккаунт уже удалён")
    if case.kind == "erase":
        anonymize_account(db, user)
        # Exports for an erased identity are no longer available.
        db.execute(delete(PrivacyRequest).where(PrivacyRequest.user_id == user.id, PrivacyRequest.kind == "export"))
    case.completed_at = utc_now()
    record_operator_action(db, f"privacy_{case.kind}_completed", "privacy_request", case.id)
    db.commit()
    return case
