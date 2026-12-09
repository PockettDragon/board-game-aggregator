from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from ..auth import get_current_user
from ..database import get_db
from ..models import Club, Game, Registration, User
from ..notifications import notify_organizer
from ..pagination import PaginationDep
from ..queries import contains
from ..schemas import GameCreate, GameOut, StatusOut
from ..serializers import serialize_game

router = APIRouter(prefix="/api/games", tags=["games"])


def game_query(db: Session):
    return db.query(Game).options(joinedload(Game.organizer), selectinload(Game.registrations))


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
    query = game_query(db)
    if not include_past:
        query = query.filter(Game.starts_at > datetime.now(UTC))
    if city and city.strip():
        query = query.filter(contains(Game.city, city))
    if game_type:
        query = query.filter(Game.game_type == game_type)
    if club_id is not None:
        query = query.filter(Game.club_id == club_id)
    games = query.order_by(Game.starts_at.asc(), Game.id.asc()).limit(page.limit).offset(page.offset).all()
    return [serialize_game(game, current_user.id) for game in games]


@router.get("/{game_id}", response_model=GameOut)
def get_game(game_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    game = game_query(db).filter(Game.id == game_id).first()
    if game is None:
        raise HTTPException(status_code=404, detail="Игра не найдена")
    return serialize_game(game, current_user.id)


@router.post("", response_model=GameOut, status_code=status.HTTP_201_CREATED)
def create_game(payload: GameCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if payload.club_id is not None and db.get(Club, payload.club_id) is None:
        raise HTTPException(status_code=404, detail="Клуб не найден")
    game = Game(**payload.model_dump(), creator_user_id=current_user.id)
    db.add(game)
    db.commit()
    return serialize_game(game_query(db).filter(Game.id == game.id).one(), current_user.id)


@router.post("/{game_id}/registrations", response_model=StatusOut, status_code=status.HTTP_201_CREATED)
def register_for_game(
    game_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    game = game_query(db).filter(Game.id == game_id).first()
    if game is None:
        raise HTTPException(status_code=404, detail="Игра не найдена")
    if game.creator_user_id == current_user.id:
        raise HTTPException(status_code=409, detail="Вы организатор этой игры")
    if game.starts_at <= datetime.now(UTC):
        raise HTTPException(status_code=409, detail="Игра уже началась или прошла")
    if db.query(Registration).filter_by(game_id=game_id, user_id=current_user.id).first():
        raise HTTPException(status_code=409, detail="Вы уже записаны на эту игру")
    # Данные для уведомления берём до commit: после него объекты помечаются устаревшими.
    organizer_telegram_id, game_title, player_name = game.organizer.telegram_id, game.title, current_user.display_name
    # Атомарный захват места: два одновременных запроса не превысят вместимость.
    result = db.execute(
        update(Game)
        .where(Game.id == game_id, Game.reserved_count < Game.max_players)
        .values(reserved_count=Game.reserved_count + 1)
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Свободных мест больше нет")
    db.add(Registration(game_id=game_id, user_id=current_user.id))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Вы уже записаны на эту игру") from exc
    # Уведомление уходит после ответа и не задерживает запись; сбой отправки её не отменяет.
    background_tasks.add_task(notify_organizer, organizer_telegram_id, game_title, player_name)
    return StatusOut(status="registered", message="Вы записаны на игру")


@router.delete("/{game_id}/registrations", response_model=StatusOut)
def cancel_registration(game_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    registration = db.query(Registration).filter_by(game_id=game_id, user_id=current_user.id).first()
    if registration is None:
        raise HTTPException(status_code=404, detail="Активная запись не найдена")
    db.delete(registration)
    db.execute(
        update(Game).where(Game.id == game_id, Game.reserved_count > 0).values(reserved_count=Game.reserved_count - 1)
    )
    db.commit()
    return StatusOut(status="cancelled", message="Запись отменена")
