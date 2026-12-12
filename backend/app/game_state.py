from fastapi import HTTPException
from sqlalchemy import update
from sqlalchemy.orm import Session, joinedload

from .models import Game, GameStatus, GameTransition, Registration, RegistrationStatus, User, utc_now
from .notifications import enqueue_registration


def game_query(db: Session):
    return db.query(Game).options(joinedload(Game.organizer), joinedload(Game.registrations))


def lock_game(db: Session, game_id: int) -> Game:
    # Первый запрос к состоянию встречи — пишущий. SQLite сериализует записи,
    # PostgreSQL блокирует строку встречи до конца транзакции.
    result = db.execute(
        update(Game).where(Game.id == game_id).values(status=Game.status),
        execution_options={"synchronize_session": False},
    )
    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Игра не найдена")
    return game_query(db).filter(Game.id == game_id).populate_existing().one()


def require_owner(game: Game, actor: User) -> None:
    if game.creator_user_id != actor.id:
        raise HTTPException(status_code=403, detail="Управлять встречей может её организатор")


def transition_game(db: Session, game: Game, status: GameStatus, actor_user_id: int | None) -> None:
    if game.status == status:
        return
    if game.status != "published":
        raise HTTPException(status_code=409, detail="Встреча уже закрыта")
    if status == "completed" and game.starts_at > utc_now():
        raise HTTPException(status_code=409, detail="Встреча ещё не началась")
    db.add(GameTransition(game_id=game.id, previous_status=game.status, status=status, actor_user_id=actor_user_id))
    game.status = status
    if status == "cancelled":
        for registration in game.registrations:
            transition_registration(db, game, registration, "cancelled", actor_user_id)


def transition_registration(
    db: Session,
    game: Game,
    registration: Registration,
    status: RegistrationStatus,
    actor_user_id: int | None,
) -> None:
    previous = registration.status
    if previous == status:
        return
    db.add(
        GameTransition(
            game_id=game.id,
            registration=registration,
            previous_status=previous,
            status=status,
            actor_user_id=actor_user_id,
        )
    )
    registration.status = status
    enqueue_registration(db, game, registration)
