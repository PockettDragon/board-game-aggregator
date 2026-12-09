from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import Club, User
from ..pagination import PaginationDep
from ..queries import upcoming_game_counts
from ..schemas import ClubOut
from ..serializers import serialize_club

router = APIRouter(prefix="/api/clubs", tags=["clubs"])


@router.get("", response_model=list[ClubOut])
def list_clubs(
    page: PaginationDep,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    clubs = db.query(Club).order_by(Club.name, Club.id).limit(page.limit).offset(page.offset).all()
    counts = upcoming_game_counts(db)
    return [serialize_club(club, counts.get(club.id, 0)) for club in clubs]


@router.get("/{club_id}", response_model=ClubOut)
def get_club(club_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    club = db.get(Club, club_id)
    if club is None:
        raise HTTPException(status_code=404, detail="Клуб не найден")
    return serialize_club(club, upcoming_game_counts(db).get(club.id, 0))
