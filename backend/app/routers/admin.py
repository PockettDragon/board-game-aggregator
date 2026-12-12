from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import lock_user, require_admin
from ..database import get_db
from ..game_state import lock_game, transition_game, transition_registration
from ..models import Club, Game, User
from ..moderation import attendee_for_update, list_participants, record_operator_action
from ..pagination import PaginationDep
from ..queries import upcoming_game_counts
from ..schemas import (
    AdminGameOut,
    AdminUserOut,
    AttendanceUpdate,
    ClubAccessUpdate,
    ClubCreate,
    ClubOut,
    ParticipantOut,
    StatusOut,
    UserAccessUpdate,
)
from ..serializers import serialize_club

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/games", response_model=list[AdminGameOut])
def admin_list_games(page: PaginationDep, db: Session = Depends(get_db)):
    response = [
        AdminGameOut.model_validate(game)
        for game in db.query(Game).order_by(Game.starts_at.desc(), Game.id.desc()).limit(page.limit).offset(page.offset)
    ]
    record_operator_action(db, "games_listed", "game")
    db.commit()
    return response


@router.get("/users", response_model=list[AdminUserOut])
def admin_list_users(page: PaginationDep, db: Session = Depends(get_db)):
    response = [
        AdminUserOut.model_validate(user)
        for user in db.query(User)
        .filter(User.telegram_id.is_not(None))
        .order_by(User.id.desc())
        .limit(page.limit)
        .offset(page.offset)
    ]
    record_operator_action(db, "users_listed", "user")
    db.commit()
    return response


@router.patch("/users/{user_id}/access", response_model=AdminUserOut)
def admin_user_access(user_id: int, payload: UserAccessUpdate, db: Session = Depends(get_db)):
    user = lock_user(db, user_id)
    if user.telegram_id is None:
        raise HTTPException(404, "Аккаунт не найден")
    changes = payload.model_dump(exclude_none=True)
    if not changes:
        raise HTTPException(422, "Передайте хотя бы один параметр доступа")
    if "organizer_approved" in changes:
        user.organizer_approved = changes["organizer_approved"]
        action = "organizer_approved" if user.organizer_approved else "organizer_revoked"
        record_operator_action(db, action, "user", user.id)
    if "blocked" in changes:
        user.blocked = changes["blocked"]
        action = "user_blocked" if user.blocked else "user_unblocked"
        record_operator_action(db, action, "user", user.id)
    response = AdminUserOut.model_validate(user)
    db.commit()
    return response


@router.post("/clubs", response_model=ClubOut, status_code=201)
def admin_create_club(payload: ClubCreate, db: Session = Depends(get_db)):
    club = Club(**payload.model_dump())
    db.add(club)
    db.flush()
    record_operator_action(db, "club_created", "club", club.id)
    response = serialize_club(club)
    db.commit()
    return response


@router.put("/clubs/{club_id}", response_model=ClubOut)
def admin_update_club(club_id: int, payload: ClubCreate, db: Session = Depends(get_db)):
    club = db.get(Club, club_id, with_for_update=True)
    if club is None:
        raise HTTPException(status_code=404, detail="Клуб не найден")
    for key, value in payload.model_dump().items():
        setattr(club, key, value)
    record_operator_action(db, "club_updated", "club", club.id)
    response = serialize_club(club, upcoming_game_counts(db).get(club.id, 0))
    db.commit()
    return response


@router.patch("/clubs/{club_id}/access", response_model=ClubOut)
def admin_club_access(club_id: int, payload: ClubAccessUpdate, db: Session = Depends(get_db)):
    club = db.get(Club, club_id, with_for_update=True)
    if club is None:
        raise HTTPException(404, "Клуб не найден")
    club.pilot_approved = payload.pilot_approved
    record_operator_action(db, "club_approved" if club.pilot_approved else "club_revoked", "club", club.id)
    response = serialize_club(club, upcoming_game_counts(db).get(club.id, 0))
    db.commit()
    return response


@router.delete("/games/{game_id}", response_model=StatusOut)
def admin_remove_publication(game_id: int, db: Session = Depends(get_db)):
    game = lock_game(db, game_id)
    if not game.moderated:
        if game.status == "published":
            transition_game(db, game, "cancelled", None)
        game.moderated = True
        record_operator_action(db, "publication_removed", "game", game.id)
        db.commit()
    return StatusOut(status="removed")


@router.get("/games/{game_id}/registrations", response_model=list[ParticipantOut])
def admin_participants(game_id: int, db: Session = Depends(get_db)):
    game = db.get(Game, game_id)
    if game is None:
        raise HTTPException(404, "Игра не найдена")
    response = list_participants(db, game)
    record_operator_action(db, "participants_viewed", "game", game.id)
    db.commit()
    return response


@router.patch("/games/{game_id}/registrations/{user_id}", response_model=StatusOut)
def admin_attendance(game_id: int, user_id: int, payload: AttendanceUpdate, db: Session = Depends(get_db)):
    game = lock_game(db, game_id)
    registration = attendee_for_update(game, user_id, payload)
    transition_registration(db, game, registration, payload.status, None)
    record_operator_action(db, f"attendance_{payload.status}", "registration", registration.id)
    db.commit()
    return StatusOut(status=payload.status)
