import re
from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator, with_config
from typing_extensions import TypedDict

from .links import secure_link
from .models import GameStatus, RegistrationStatus


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str = Field(min_length=2, max_length=80)
    city: str = Field(min_length=2, max_length=80)
    interests: list[Annotated[str, Field(max_length=80)]] = Field(default_factory=list, max_length=15)
    experience: Literal["Новичок", "Есть опыт", "Опытный"]
    role: Literal["player", "master", "organizer"]
    master_specialization: str = Field(default="", max_length=120)
    master_bio: str = Field(default="", max_length=1200)
    discoverable: bool = False
    organizer_contact: str = Field(default="", max_length=240)

    @field_validator("organizer_contact")
    @classmethod
    def validate_contact(cls, value: str) -> str:
        if value and not re.fullmatch(r"https://t\.me/[A-Za-z][A-Za-z0-9_]{0,31}", value):
            raise ValueError("Укажите HTTPS-ссылку на публичный Telegram-канал")
        return value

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
    organizer_contact: str
    can_publish: bool
    blocked: bool
    player_search_enabled: bool
    rules_version: str | None
    consent_version: str | None
    model_config = ConfigDict(from_attributes=True)


class PublicUserOut(BaseModel):
    display_name: str
    city: str
    experience: str
    role: str


def future_start(value: datetime) -> datetime:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    if value <= datetime.now(UTC):
        raise ValueError("Дата игры должна быть в будущем")
    return value.astimezone(UTC)


def strip_text(value: str) -> str:
    value = value.strip()
    if len(value) < 2:
        raise ValueError("Введите не менее двух символов")
    return value


Title = Annotated[str, Field(min_length=2, max_length=120), AfterValidator(strip_text)]
Description = Annotated[str, Field(max_length=2000)]
GameType = Literal["board", "rpg"]
StartTime = Annotated[datetime, AfterValidator(future_start)]
City = Annotated[str, Field(min_length=2, max_length=80), AfterValidator(strip_text)]
Venue = Annotated[str, Field(min_length=2, max_length=240), AfterValidator(strip_text)]
Capacity = Annotated[int, Field(ge=1, le=50)]
Price = Annotated[float, Field(ge=0, le=100000)]
Experience = Literal["Любой", "Новичок", "Есть опыт", "Опытный"]


class GameCreate(BaseModel):
    entrance: str = Field(default="", max_length=240)
    price_details: str = Field(default="", max_length=240)
    language: str = Field(default="", max_length=60)
    rpg_system: str = Field(default="", max_length=80)
    participation_rules: str = Field(default="", max_length=1000)
    solo_welcome: bool = True
    duration_minutes: int | None = Field(default=None, ge=1, le=1440)
    title: Title
    description: Description = ""
    game_type: GameType
    starts_at: StartTime
    city: City
    venue: Venue
    max_players: Capacity
    price: Price = 0
    experience: Experience = "Любой"
    club_id: int | None = None


@with_config(ConfigDict(extra="forbid"))
class GamePatch(TypedDict, total=False):
    entrance: Annotated[str, Field(max_length=240)]
    price_details: Annotated[str, Field(max_length=240)]
    language: Annotated[str, Field(max_length=60)]
    rpg_system: Annotated[str, Field(max_length=80)]
    participation_rules: Annotated[str, Field(max_length=1000)]
    solo_welcome: bool
    duration_minutes: Annotated[int, Field(ge=1, le=1440)] | None
    title: Title
    description: Description
    game_type: GameType
    starts_at: StartTime
    city: City
    venue: Venue
    max_players: Capacity
    price: Price
    experience: Experience
    club_id: int | None


class GameCapacityUpdate(BaseModel):
    max_players: Capacity


class GameStatusUpdate(BaseModel):
    reason: str = Field(default="", max_length=500)
    status: Literal["cancelled", "completed"]


class AttendanceUpdate(BaseModel):
    status: Literal["attended", "no_show", "cancelled"]


class GameOut(BaseModel):
    entrance: str
    price_details: str
    language: str
    rpg_system: str
    participation_rules: str
    cancellation_reason: str
    solo_welcome: bool
    duration_minutes: int | None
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
    organizer_contact: str = ""
    organizer_id: int
    club_id: int | None
    is_registered: bool = False
    status: GameStatus
    registration_status: RegistrationStatus | None = None


class ClubCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    address: str = Field(min_length=2, max_length=240)
    city: str = Field(default="Москва", min_length=2, max_length=80)
    description: str = Field(default="", max_length=2000)
    contacts: str = Field(default="", max_length=160)
    website: str = Field(default="", max_length=300)
    games: list[Annotated[str, Field(max_length=120)]] = Field(default_factory=list, max_length=30)

    @field_validator("website")
    @classmethod
    def validate_website(cls, value: str) -> str:
        if value and not secure_link(value):
            raise ValueError("Укажите HTTPS-ссылку на сайт площадки")
        return value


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
    pilot_approved: bool


class AdminGameOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    city: str
    starts_at: datetime
    status: GameStatus
    moderated: bool


class AdminUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    telegram_id: int
    display_name: str
    city: str
    role: str
    organizer_approved: bool
    blocked: bool


class StatusOut(BaseModel):
    status: str
    message: str = ""


class PolicyOut(BaseModel):
    rules_version: str
    rules_url: str
    privacy_url: str
    complaints_url: str
    consent_version: str
    consent_url: str


class PolicyAcceptance(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rules_version: str = Field(max_length=50)
    consent_version: str | None = Field(default=None, max_length=50)


class PrivacyRequestIn(BaseModel):
    kind: Literal["export", "erase"]


class PrivacyRequestOut(PrivacyRequestIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: Literal["pending", "completed"]
    created_at: datetime
    completed_at: datetime | None


class OperatorPrivacyRequestOut(PrivacyRequestOut):
    user_id: int


class UserAccessUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    organizer_approved: bool | None = None
    blocked: bool | None = None


class ClubAccessUpdate(BaseModel):
    pilot_approved: bool


class ParticipantOut(BaseModel):
    user_id: int
    display_name: str
    status: RegistrationStatus
