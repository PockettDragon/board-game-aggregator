import json
from datetime import timezone
from typing import Optional
from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload
from .auth import get_current_user, require_admin
from .config import settings
from .database import Base, SessionLocal, engine, get_db
from .models import Club, Game, Registration, User
from .notifications import notify_organizer
from .schemas import ClubCreate, ClubOut, GameCreate, GameOut, ProfileOut, ProfileUpdate, PublicUserOut
from .seed import seed_demo_data

app = FastAPI(title="TableUp API", version="0.1.0", description="API пилотной версии TableUp")
app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins, allow_credentials=False, allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
def startup() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_demo_data(db)


def interests_from_user(user: User) -> list[str]:
    try:
        return json.loads(user.interests or "[]")
    except json.JSONDecodeError:
        return []


def serialize_profile(user: User) -> ProfileOut:
    return ProfileOut(id=user.id, telegram_id=user.telegram_id, display_name=user.display_name, city=user.city, interests=interests_from_user(user), experience=user.experience, role=user.role, master_specialization=user.master_specialization, master_bio=user.master_bio)


def serialize_public_user(user: User) -> PublicUserOut:
    return PublicUserOut(id=user.id, display_name=user.display_name, city=user.city, interests=interests_from_user(user), experience=user.experience, role=user.role, master_specialization=user.master_specialization, master_bio=user.master_bio)


def serialize_game(game: Game, current_user_id: int | None = None) -> GameOut:
    registered = current_user_id is not None and any(item.user_id == current_user_id for item in game.registrations)
    return GameOut(id=game.id, title=game.title, description=game.description, game_type=game.game_type, starts_at=game.starts_at, city=game.city, venue=game.venue, max_players=game.max_players, participants_count=game.reserved_count, available_places=max(0, game.max_players - game.reserved_count), price=game.price, experience=game.experience, organizer_name=game.organizer.display_name, organizer_id=game.creator_user_id, club_id=game.club_id, is_registered=registered)


def serialize_club(club: Club) -> ClubOut:
    try:
        games = json.loads(club.games or "[]")
    except json.JSONDecodeError:
        games = []
    return ClubOut(id=club.id, name=club.name, address=club.address, city=club.city, description=club.description, contacts=club.contacts, website=club.website, games=games)


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "tableup-api"}


@app.get("/api/me", response_model=ProfileOut)
def get_me(current_user: User = Depends(get_current_user)):
    return serialize_profile(current_user)


@app.put("/api/me", response_model=ProfileOut)
def update_me(payload: ProfileUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    current_user.display_name = payload.display_name
    current_user.city = payload.city
    current_user.interests = json.dumps(payload.interests, ensure_ascii=False)
    current_user.experience = payload.experience
    current_user.role = payload.role
    current_user.master_specialization = payload.master_specialization
    current_user.master_bio = payload.master_bio
    db.commit()
    db.refresh(current_user)
    return serialize_profile(current_user)


@app.get("/api/users", response_model=list[PublicUserOut])
def list_users(city: Optional[str] = Query(default=None, max_length=80), db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    query = db.query(User).filter(User.id != current_user.id)
    if city:
        query = query.filter(User.city.ilike(f"%{city.strip()}%"))
    return [serialize_public_user(user) for user in query.order_by(User.display_name).limit(100).all()]


@app.get("/api/games", response_model=list[GameOut])
def list_games(city: Optional[str] = Query(default=None, max_length=80), game_type: Optional[str] = Query(default=None, pattern="^(board|rpg)$"), db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    query = db.query(Game).options(joinedload(Game.organizer), joinedload(Game.registrations))
    if city:
        query = query.filter(Game.city.ilike(f"%{city.strip()}%"))
    if game_type:
        query = query.filter(Game.game_type == game_type)
    return [serialize_game(game, current_user.id) for game in query.order_by(Game.starts_at.asc()).all()]


@app.get("/api/games/{game_id}", response_model=GameOut)
def get_game(game_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    game = db.query(Game).options(joinedload(Game.organizer), joinedload(Game.registrations)).filter(Game.id == game_id).first()
    if game is None:
        raise HTTPException(status_code=404, detail="Игра не найдена")
    return serialize_game(game, current_user.id)


@app.post("/api/games", response_model=GameOut, status_code=status.HTTP_201_CREATED)
def create_game(payload: GameCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if payload.club_id is not None and db.query(Club).filter(Club.id == payload.club_id).first() is None:
        raise HTTPException(status_code=404, detail="Клуб не найден")
    game_data = payload.model_dump()
    starts_at = game_data["starts_at"]
    game_data["starts_at"] = starts_at.astimezone(timezone.utc) if starts_at.tzinfo else starts_at.replace(tzinfo=timezone.utc)
    game = Game(**game_data, creator_user_id=current_user.id)
    db.add(game)
    db.commit()
    game_id = game.id
    game = db.query(Game).options(joinedload(Game.organizer), joinedload(Game.registrations)).filter(Game.id == game_id).one()
    return serialize_game(game, current_user.id)


@app.post("/api/games/{game_id}/registrations", status_code=status.HTTP_201_CREATED)
async def register_for_game(game_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    game = db.query(Game).options(joinedload(Game.organizer)).filter(Game.id == game_id).first()
    if game is None:
        raise HTTPException(status_code=404, detail="Игра не найдена")
    if game.creator_user_id == current_user.id:
        raise HTTPException(status_code=409, detail="Вы организатор этой игры")
    if db.query(Registration).filter_by(game_id=game_id, user_id=current_user.id).first():
        raise HTTPException(status_code=409, detail="Вы уже записаны на эту игру")
    result = db.execute(update(Game).where(Game.id == game_id, Game.reserved_count < Game.max_players).values(reserved_count=Game.reserved_count + 1))
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Свободных мест больше нет")
    db.add(Registration(game_id=game_id, user_id=current_user.id))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Вы уже записаны на эту игру") from exc
    await notify_organizer(game.organizer.telegram_id, game.title, current_user.display_name)
    return {"status": "registered", "message": "Вы записаны на игру"}


@app.delete("/api/games/{game_id}/registrations")
def cancel_registration(game_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    registration = db.query(Registration).filter_by(game_id=game_id, user_id=current_user.id).first()
    if registration is None:
        raise HTTPException(status_code=404, detail="Активная запись не найдена")
    db.delete(registration)
    db.execute(update(Game).where(Game.id == game_id, Game.reserved_count > 0).values(reserved_count=Game.reserved_count - 1))
    db.commit()
    return {"status": "cancelled", "message": "Запись отменена"}


@app.get("/api/clubs", response_model=list[ClubOut])
def list_clubs(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return [serialize_club(club) for club in db.query(Club).order_by(Club.name).all()]


@app.get("/api/clubs/{club_id}", response_model=ClubOut)
def get_club(club_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    club = db.query(Club).filter(Club.id == club_id).first()
    if club is None:
        raise HTTPException(status_code=404, detail="Клуб не найден")
    return serialize_club(club)


@app.get("/api/admin/games", dependencies=[Depends(require_admin)])
def admin_list_games(db: Session = Depends(get_db)):
    return [{"id": game.id, "title": game.title, "city": game.city, "starts_at": game.starts_at} for game in db.query(Game).order_by(Game.starts_at.desc()).all()]


@app.get("/api/admin/users", dependencies=[Depends(require_admin)])
def admin_list_users(db: Session = Depends(get_db)):
    return [{"id": user.id, "telegram_id": user.telegram_id, "display_name": user.display_name, "city": user.city, "role": user.role} for user in db.query(User).order_by(User.id.desc()).limit(500).all()]


@app.post("/api/admin/clubs", response_model=ClubOut, status_code=201, dependencies=[Depends(require_admin)])
def admin_create_club(payload: ClubCreate, db: Session = Depends(get_db)):
    club = Club(name=payload.name, address=payload.address, city=payload.city, description=payload.description, contacts=payload.contacts, website=payload.website, games=json.dumps(payload.games, ensure_ascii=False))
    db.add(club)
    db.commit()
    db.refresh(club)
    return serialize_club(club)


@app.put("/api/admin/clubs/{club_id}", response_model=ClubOut, dependencies=[Depends(require_admin)])
def admin_update_club(club_id: int, payload: ClubCreate, db: Session = Depends(get_db)):
    club = db.query(Club).filter(Club.id == club_id).first()
    if club is None:
        raise HTTPException(status_code=404, detail="Клуб не найден")
    for key, value in payload.model_dump(exclude={"games"}).items():
        setattr(club, key, value)
    club.games = json.dumps(payload.games, ensure_ascii=False)
    db.commit()
    db.refresh(club)
    return serialize_club(club)


@app.delete("/api/admin/games/{game_id}", dependencies=[Depends(require_admin)])
def admin_delete_game(game_id: int, db: Session = Depends(get_db)):
    game = db.query(Game).filter(Game.id == game_id).first()
    if game is None:
        raise HTTPException(status_code=404, detail="Игра не найдена")
    db.delete(game)
    db.commit()
    return {"status": "deleted"}
