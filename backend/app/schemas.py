from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProfileUpdate(BaseModel):
    display_name: str = Field(min_length=2, max_length=80)
    city: str = Field(min_length=2, max_length=80)
    interests: list[str] = Field(default_factory=list, max_length=15)
    experience: Literal["Новичок", "Есть опыт", "Опытный"]
    role: Literal["player", "master", "organizer"]
    master_specialization: str = Field(default="", max_length=120)
    master_bio: str = Field(default="", max_length=1200)
    discoverable: bool = False

    @field_validator("display_name", "city")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Поле не может быть пустым")
        return value

    @field_validator("interests")
    @classmethod
    def clean_interests(cls, values: list[str]) -> list[str]:
        return list(dict.fromkeys(item.strip()[:40] for item in values if item.strip()))


class ProfileOut(BaseModel):
    id: int
    telegram_id: int
    display_name: str
    city: str
    interests: list[str]
    experience: str
    role: str
    master_specialization: str
    master_bio: str
    discoverable: bool
    model_config = ConfigDict(from_attributes=True)


class PublicUserOut(BaseModel):
    """Публичный профиль: без Telegram ID и без признака видимости."""

    id: int
    display_name: str
    city: str
    interests: list[str]
    experience: str
    role: str
    master_specialization: str
    master_bio: str


class GameCreate(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=2000)
    game_type: Literal["board", "rpg"]
    starts_at: datetime
    city: str = Field(min_length=2, max_length=80)
    venue: str = Field(min_length=2, max_length=240)
    max_players: int = Field(ge=2, le=50)
    price: float = Field(default=0, ge=0, le=100000)
    experience: Literal["Любой", "Новичок", "Есть опыт", "Опытный"] = "Любой"
    club_id: int | None = None

    @field_validator("starts_at")
    @classmethod
    def require_future_date(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        if value <= datetime.now(UTC):
            raise ValueError("Дата игры должна быть в будущем")
        return value

    @field_validator("title", "city", "venue")
    @classmethod
    def strip_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Поле не может быть пустым")
        return value


class GameOut(BaseModel):
    id: int
    title: str
    description: str
    game_type: str
    starts_at: datetime
    city: str
    venue: str
    max_players: int
    participants_count: int
    available_places: int
    price: float
    experience: str
    organizer_name: str
    organizer_id: int
    club_id: int | None
    is_registered: bool = False


class ClubCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    address: str = Field(min_length=2, max_length=240)
    city: str = Field(default="Москва", min_length=2, max_length=80)
    description: str = Field(default="", max_length=2000)
    contacts: str = Field(default="", max_length=160)
    website: str = Field(default="", max_length=300)
    games: list[str] = Field(default_factory=list, max_length=30)


class ClubOut(BaseModel):
    id: int
    name: str
    address: str
    city: str
    description: str
    contacts: str
    website: str
    games: list[str]
    upcoming_games_count: int = 0


class AdminGameOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    city: str
    starts_at: datetime


class AdminUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    telegram_id: int
    display_name: str
    city: str
    role: str


class StatusOut(BaseModel):
    status: str
    message: str = ""
