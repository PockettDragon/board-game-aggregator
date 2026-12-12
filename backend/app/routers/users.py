from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..auth import get_authenticated_user, get_current_user, lock_current_user, require_rules
from ..config import settings
from ..database import get_db
from ..models import User
from ..pagination import PaginationDep
from ..queries import contains
from ..schemas import ProfileOut, ProfileUpdate, PublicUserOut
from ..serializers import serialize_profile, serialize_public_user

router = APIRouter(prefix="/api", tags=["users"])


@router.get("/me", response_model=ProfileOut)
def get_me(current_user: User = Depends(get_authenticated_user)):
    return serialize_profile(current_user)


@router.put("/me", response_model=ProfileOut)
def update_me(
    payload: ProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    current_user = lock_current_user(db, current_user)
    require_rules(current_user)
    current_user.display_name = payload.display_name
    current_user.city = payload.city
    current_user.interests = payload.interests
    current_user.experience = payload.experience
    current_user.role = payload.role
    current_user.master_specialization = payload.master_specialization
    current_user.master_bio = payload.master_bio
    current_user.organizer_contact = payload.organizer_contact
    current_user.discoverable = payload.discoverable if settings.player_search_enabled else False
    db.commit()
    db.refresh(current_user)
    return serialize_profile(current_user)


@router.get("/users", response_model=list[PublicUserOut])
def list_users(
    page: PaginationDep,
    city: Annotated[str | None, Query(max_length=80)] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Игроки, которые сами разрешили показывать свой профиль в поиске."""
    if not settings.player_search_enabled:
        return []
    query = db.query(User).filter(User.id != current_user.id, User.discoverable.is_(True), User.blocked.is_(False))
    if city and city.strip():
        query = query.filter(contains(User.city, city))
    users = query.order_by(User.display_name, User.id).limit(page.limit).offset(page.offset).all()
    return [serialize_public_user(user) for user in users]
