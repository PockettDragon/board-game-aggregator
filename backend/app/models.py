from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base
from .db_types import UTCDateTime

GameStatus = Literal["published", "cancelled", "completed"]
RegistrationStatus = Literal["registered", "cancelled", "attended", "no_show"]


def utc_now() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Telegram ID давно превышает 2**31, поэтому BigInteger (иначе PostgreSQL отклонит значения).
    telegram_id: Mapped[int | None] = mapped_column(BigInteger, unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(80), default="Игрок")
    city: Mapped[str] = mapped_column(String(80), default="Москва")
    interests: Mapped[list[str]] = mapped_column(JSON, default=list)
    experience: Mapped[str] = mapped_column(String(30), default="Новичок")
    # Роль — самоописание профиля. Никакие права доступа на неё не опираются (админка — по ADMIN_TOKEN).
    role: Mapped[str] = mapped_column(String(20), default="player")
    master_specialization: Mapped[str] = mapped_column(String(120), default="")
    master_bio: Mapped[str] = mapped_column(Text, default="")
    # Пользователь виден в поиске игроков только если сам это разрешил.
    discoverable: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    organizer_approved: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    blocked: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    organizer_contact: Mapped[str] = mapped_column(String(240), default="", server_default="")
    rules_version: Mapped[str | None] = mapped_column(String(50))
    rules_accepted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    consent_version: Mapped[str | None] = mapped_column(String(50))
    consent_accepted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    games: Mapped[list["Game"]] = relationship(back_populates="organizer")
    registrations: Mapped[list["Registration"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Club(Base):
    __tablename__ = "clubs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    address: Mapped[str] = mapped_column(String(240))
    city: Mapped[str] = mapped_column(String(80), default="Москва")
    description: Mapped[str] = mapped_column(Text, default="")
    contacts: Mapped[str] = mapped_column(String(160), default="")
    website: Mapped[str] = mapped_column(String(300), default="")
    pilot_approved: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    games: Mapped[list[str]] = mapped_column(JSON, default=list)


class Game(Base):
    __tablename__ = "games"
    __table_args__ = (
        CheckConstraint("status IN ('published', 'cancelled', 'completed')", name="ck_game_status"),
        CheckConstraint("max_players BETWEEN 1 AND 50", name="ck_game_max_players"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(120), index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    game_type: Mapped[str] = mapped_column(String(20), index=True)
    starts_at: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    city: Mapped[str] = mapped_column(String(80), default="Москва", index=True)
    entrance: Mapped[str] = mapped_column(String(240), default="", server_default="")
    price_details: Mapped[str] = mapped_column(String(240), default="", server_default="")
    language: Mapped[str] = mapped_column(String(60), default="", server_default="")
    rpg_system: Mapped[str] = mapped_column(String(80), default="", server_default="")
    participation_rules: Mapped[str] = mapped_column(String(1000), default="", server_default="")
    cancellation_reason: Mapped[str] = mapped_column(String(500), default="", server_default="")
    solo_welcome: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    duration_minutes: Mapped[int | None] = mapped_column(Integer)
    venue: Mapped[str] = mapped_column(String(240))
    max_players: Mapped[int] = mapped_column(Integer, default=4)
    status: Mapped[GameStatus] = mapped_column(String(20), default="published", server_default="published")
    moderated: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    price: Mapped[float] = mapped_column(Float, default=0)
    experience: Mapped[str] = mapped_column(String(30), default="Любой")
    creator_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    club_id: Mapped[int | None] = mapped_column(ForeignKey("clubs.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    organizer: Mapped[User] = relationship(back_populates="games")
    registrations: Mapped[list["Registration"]] = relationship(back_populates="game", cascade="all, delete-orphan")

    @property
    def active_registrations(self) -> list["Registration"]:
        return [registration for registration in self.registrations if registration.status == "registered"]


class Registration(Base):
    __tablename__ = "registrations"
    __table_args__ = (
        UniqueConstraint("user_id", "game_id", name="uq_user_game_registration"),
        CheckConstraint("status IN ('registered', 'cancelled', 'attended', 'no_show')", name="ck_registration_status"),
        Index("ix_registrations_game_status", "game_id", "status"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    status: Mapped[RegistrationStatus] = mapped_column(String(20), default="registered", server_default="registered")
    user: Mapped[User] = relationship(back_populates="registrations")
    game: Mapped[Game] = relationship(back_populates="registrations")


class GameEdit(Base):
    """Only fields that changed are stored, in one transaction with Telegram outbox entries."""

    __tablename__ = "game_edits"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), index=True)
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    before: Mapped[dict] = mapped_column(JSON)
    after: Mapped[dict] = mapped_column(JSON)
    changed_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)


class GameTransition(Base):
    """История состояния встречи или одной записи. Пустой актор означает неизвестный источник."""

    __tablename__ = "game_transitions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), index=True)
    registration_id: Mapped[int | None] = mapped_column(ForeignKey("registrations.id", ondelete="CASCADE"))
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    previous_status: Mapped[str | None] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20))
    changed_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    registration: Mapped[Registration | None] = relationship()


class OperatorAudit(Base):
    __tablename__ = "operator_audit"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    action: Mapped[str] = mapped_column(String(50))
    target_type: Mapped[str] = mapped_column(String(30))
    target_id: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)


class PrivacyRequest(Base):
    __tablename__ = "privacy_requests"
    __table_args__ = (
        Index(
            "uq_privacy_requests_pending",
            "user_id",
            "kind",
            unique=True,
            sqlite_where=text("completed_at IS NULL"),
            postgresql_where=text("completed_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(12))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    @property
    def status(self) -> str:
        return "completed" if self.completed_at else "pending"


class Notification(Base):
    """Telegram outbox. Store references only, never Telegram IDs or message bodies."""

    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_due", "status", "available_at"),
        Index("ix_notifications_registration", "registration_id", "user_id", "kind"),
        CheckConstraint("status IN ('pending', 'sending', 'sent', 'failed', 'skipped')", name="ck_notification_status"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"))
    registration_id: Mapped[int] = mapped_column(ForeignKey("registrations.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    dedup_key: Mapped[str] = mapped_column(String(100), unique=True)
    kind: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(12), default="pending")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str | None] = mapped_column(String(40))
    available_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    sent_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    registration: Mapped[Registration] = relationship()


class TelegramAccess(Base):
    __tablename__ = "telegram_access"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    allowed: Mapped[bool] = mapped_column(Boolean)


class PilotEvent(Base):
    __tablename__ = "pilot_events"

    key: Mapped[str] = mapped_column(String(50), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    game_id: Mapped[int | None] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"))
    channel: Mapped[str] = mapped_column(String(12))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
