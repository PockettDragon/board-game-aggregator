from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import require_admin
from ..database import get_db
from ..models import Club, Game, User
from ..pagination import PaginationDep
from ..queries import upcoming_game_counts
from ..schemas import AdminGameOut, AdminUserOut, ClubCreate, ClubOut, StatusOut
from ..serializers import serialize_club

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/games", response_model=list[AdminGameOut])
def admin_list_games(page: PaginationDep, db: Session = Depends(get_db)):
    return db.query(Game).order_by(Game.starts_at.desc(), Game.id.desc()).limit(page.limit).offset(page.offset).all()


@router.get("/users", response_model=list[AdminUserOut])
def admin_list_users(page: PaginationDep, db: Session = Depends(get_db)):
    return db.query(User).order_by(User.id.desc()).limit(page.limit).offset(page.offset).all()


@router.post("/clubs", response_model=ClubOut, status_code=201)
def admin_create_club(payload: ClubCreate, db: Session = Depends(get_db)):
    club = Club(**payload.model_dump())
    db.add(club)
    db.commit()
    db.refresh(club)
    return serialize_club(club)


@router.put("/clubs/{club_id}", response_model=ClubOut)
def admin_update_club(club_id: int, payload: ClubCreate, db: Session = Depends(get_db)):
    club = db.get(Club, club_id)
    if club is None:
        raise HTTPException(status_code=404, detail="Клуб не найден")
    for key, value in payload.model_dump().items():
        setattr(club, key, value)
    db.commit()
    db.refresh(club)
    return serialize_club(club, upcoming_game_counts(db).get(club.id, 0))


@router.delete("/games/{game_id}", response_model=StatusOut)
def admin_delete_game(game_id: int, db: Session = Depends(get_db)):
    game = db.get(Game, game_id)
    if game is None:
        raise HTTPException(status_code=404, detail="Игра не найдена")
    db.delete(game)
    db.commit()
    return StatusOut(status="deleted")
