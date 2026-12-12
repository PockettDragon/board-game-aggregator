from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.encoders import jsonable_encoder
from sqlalchemy import case
from sqlalchemy.orm import Session

from ..auth import get_current_user, lock_current_user, require_organizer, require_rules
from ..config import settings
from ..database import get_db
from ..game_state import game_query, lock_game, require_owner, transition_game, transition_registration
from ..models import Club, Game, GameEdit, GameTransition, Registration, User
from ..moderation import attendee_for_update, list_participants
from ..notifications import enqueue_change
from ..pagination import PaginationDep
from ..queries import contains
from ..schemas import (
    AttendanceUpdate,
    GameCapacityUpdate,
    GameCreate,
    GameOut,
    GamePatch,
    GameStatusUpdate,
    ParticipantOut,
    StatusOut,
)
from ..serializers import serialize_game

router = APIRouter(prefix="/api/games", tags=["games"])


@router.get("", response_model=list[GameOut])
def list_games(
    page: PaginationDep,
    city: Annotated[str | None, Query(max_length=80)] = None,
    game_type: Annotated[str | None, Query(pattern="^(board|rpg)$")] = None,
    club_id: int | None = None,
    include_past: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Каталог игр: по умолчанию только предстоящие, от ближайших к дальним."""
    query = game_query(db).filter(Game.moderated.is_(False))
    if not include_past:
        query = query.filter(Game.status == "published", Game.starts_at > datetime.now(UTC))
    if city and city.strip():
        query = query.filter(contains(Game.city, city))
    if game_type:
        query = query.filter(Game.game_type == game_type)
    if club_id is not None:
        query = query.filter(Game.club_id == club_id)
    games = query.order_by(Game.starts_at.asc(), Game.id.asc()).limit(page.limit).offset(page.offset).all()
    return [serialize_game(game, current_user.id) for game in games]


@router.get("/mine", response_model=list[GameOut])
def my_games(
    page: PaginationDep,
    scope: Literal["organized", "registered"],
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Ближайшие встречи, затем история, включая отменённые записи."""
    query = game_query(db).filter(Game.moderated.is_(False))
    upcoming = (Game.status == "published") & (Game.starts_at > datetime.now(UTC))
    if scope == "organized":
        require_organizer(current_user)
        query = query.filter(Game.creator_user_id == current_user.id)
    else:
        query = query.join(Registration).filter(Registration.user_id == current_user.id)
        upcoming &= Registration.status == "registered"
    games = (
        query.order_by(case((upcoming, 0), else_=1), case((upcoming, Game.starts_at)), Game.starts_at.desc(), Game.id)
        .limit(page.limit)
        .offset(page.offset)
        .all()
    )
    return [serialize_game(game, current_user.id) for game in games]


@router.get("/{game_id}", response_model=GameOut)
def get_game(game_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    game = game_query(db).filter(Game.id == game_id, Game.moderated.is_(False)).first()
    if game is None:
        raise HTTPException(status_code=404, detail="Игра не найдена")
    return serialize_game(game, current_user.id)


def check_publication(db: Session, game: Game, actor: User) -> None:
    club_id = game.club_id
    if settings.is_production:
        if not club_id or not game.solo_welcome:
            raise HTTPException(422, "Для пилота выберите согласованную площадку и разрешите приходить одному")
        if not actor.organizer_contact:
            raise HTTPException(422, "Укажите публичный контакт организатора в профиле")
        if not (
            game.duration_minutes
            and game.entrance.strip()
            and game.price_details.strip()
            and game.participation_rules.strip()
        ):
            raise HTTPException(422, "Укажите вход, продолжительность, состав цены и условия участия")
    if club_id is not None:
        club = db.get(Club, club_id, with_for_update=True)
        if club is None:
            raise HTTPException(404, "Клуб не найден")
        if not club.pilot_approved:
            raise HTTPException(403, "Площадка ещё не одобрена для пилота")
        if settings.is_production and (game.city != club.city or game.venue != club.address):
            raise HTTPException(422, "Город и адрес должны совпадать с согласованной площадкой")


@router.post("", response_model=GameOut, status_code=status.HTTP_201_CREATED)
def create_game(payload: GameCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    current_user = lock_current_user(db, current_user)
    require_organizer(current_user)
    require_rules(current_user)
    game = Game(**payload.model_dump(), creator_user_id=current_user.id)
    check_publication(db, game, current_user)
    db.add(game)
    db.flush()
    db.add(GameTransition(game_id=game.id, status="published", actor_user_id=current_user.id))
    db.commit()
    return serialize_game(game_query(db).filter(Game.id == game.id).one(), current_user.id)


@router.post("/{game_id}/registrations", response_model=StatusOut, status_code=status.HTTP_201_CREATED)
def register_for_game(
    game_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    current_user = lock_current_user(db, current_user)
    game = lock_game(db, game_id)
    if game.moderated:
        raise HTTPException(404, "Игра не найдена")
    require_rules(current_user)
    if game.creator_user_id == current_user.id:
        raise HTTPException(status_code=409, detail="Вы организатор этой игры")
    if game.status != "published" or game.starts_at <= datetime.now(UTC):
        raise HTTPException(status_code=409, detail="Запись на эту встречу закрыта")
    registration = next((item for item in game.registrations if item.user_id == current_user.id), None)
    if game.organizer.blocked or not game.organizer.organizer_approved:
        raise HTTPException(403, "Организатор не допущен к пилоту")
    check_publication(db, game, game.organizer)
    if registration is not None and registration.status != "cancelled":
        raise HTTPException(status_code=409, detail="Вы уже записаны на эту игру")
    if len(game.active_registrations) >= game.max_players:
        raise HTTPException(status_code=409, detail="Свободных мест больше нет")
    if registration is None:
        registration = Registration(user_id=current_user.id, game_id=game.id)
        db.add(registration)
    transition_registration(db, game, registration, "registered", current_user.id)
    db.commit()
    return StatusOut(status="registered", message="Вы записаны на игру")


@router.delete("/{game_id}/registrations", response_model=StatusOut)
def cancel_registration(game_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    current_user = lock_current_user(db, current_user)
    game = lock_game(db, game_id)
    if game.moderated:
        raise HTTPException(404, "Игра не найдена")
    registration = next((item for item in game.active_registrations if item.user_id == current_user.id), None)
    if registration is None:
        raise HTTPException(status_code=404, detail="Активная запись не найдена")
    if game.status != "published" or game.starts_at <= datetime.now(UTC):
        raise HTTPException(status_code=409, detail="Самостоятельная отмена записи закрыта")
    transition_registration(db, game, registration, "cancelled", current_user.id)
    db.commit()
    return StatusOut(status="cancelled", message="Запись отменена")


@router.patch("/{game_id}", response_model=GameOut)
def edit_game(
    game_id: int,
    payload: GamePatch,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    current_user = lock_current_user(db, current_user)
    game = lock_game(db, game_id)
    if game.moderated:
        raise HTTPException(404, "Игра не найдена")
    require_organizer(current_user)
    require_owner(game, current_user)
    require_rules(current_user)
    if game.status != "published" or game.starts_at <= datetime.now(UTC):
        raise HTTPException(409, "Изменить можно только предстоящую открытую встречу")
    if not payload:
        raise HTTPException(422, "Укажите хотя бы одно изменение")
    if payload.get("max_players", game.max_players) < len(game.active_registrations):
        raise HTTPException(409, "Лимит мест меньше числа активных записей")
    changes = {key: value for key, value in payload.items() if getattr(game, key) != value}
    before = {key: getattr(game, key) for key in changes}
    for key, value in changes.items():
        setattr(game, key, value)
    check_publication(db, game, current_user)
    if changes:
        db.add(
            GameEdit(
                game_id=game.id,
                actor_user_id=current_user.id,
                before=jsonable_encoder(before),
                after=jsonable_encoder(changes),
            )
        )
    if changes.keys() - {"max_players"}:
        enqueue_change(db, game)
    result = serialize_game(game, current_user.id)
    db.commit()
    return result


@router.patch("/{game_id}/capacity", response_model=GameOut)
def update_capacity(
    game_id: int,
    payload: GameCapacityUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return edit_game(game_id, {"max_players": payload.max_players}, db, current_user)


@router.patch("/{game_id}/status", response_model=GameOut)
def update_game_status(
    game_id: int,
    payload: GameStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    current_user = lock_current_user(db, current_user)
    game = lock_game(db, game_id)
    if game.moderated:
        raise HTTPException(404, "Игра не найдена")
    require_organizer(current_user)
    require_owner(game, current_user)
    if game.status == "published" and payload.status == "cancelled":
        reason = payload.reason.strip()
        if settings.is_production and not reason:
            raise HTTPException(422, "Укажите причину отмены встречи")
        game.cancellation_reason = reason or "Отмена организатором"
    transition_game(db, game, payload.status, current_user.id)
    result = serialize_game(game, current_user.id)
    db.commit()
    return result


@router.get("/{game_id}/registrations", response_model=list[ParticipantOut])
def participants(game_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    require_organizer(current_user)
    game = game_query(db).filter(Game.id == game_id, Game.moderated.is_(False)).first()
    if game is None:
        raise HTTPException(404, "Игра не найдена")
    require_owner(game, current_user)
    return list_participants(db, game)


@router.patch("/{game_id}/registrations/{user_id}", response_model=StatusOut)
def update_attendance(
    game_id: int,
    user_id: int,
    payload: AttendanceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    current_user = lock_current_user(db, current_user)
    game = lock_game(db, game_id)
    if game.moderated:
        raise HTTPException(404, "Игра не найдена")
    require_organizer(current_user)
    require_owner(game, current_user)
    registration = attendee_for_update(game, user_id, payload)
    transition_registration(db, game, registration, payload.status, current_user.id)
    db.commit()
    return StatusOut(status=payload.status)
