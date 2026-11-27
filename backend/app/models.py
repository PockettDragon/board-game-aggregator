from datetime import datetime, timezone
from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(80), default="Игрок")
    city: Mapped[str] = mapped_column(String(80), default="Москва")
    interests: Mapped[str] = mapped_column(Text, default="[]")
    experience: Mapped[str] = mapped_column(String(30), default="Новичок")
    role: Mapped[str] = mapped_column(String(20), default="player")
    master_specialization: Mapped[str] = mapped_column(String(120), default="")
    master_bio: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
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
    games: Mapped[str] = mapped_column(Text, default="[]")


class Game(Base):
    __tablename__ = "games"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(120), index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    game_type: Mapped[str] = mapped_column(String(20), index=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    city: Mapped[str] = mapped_column(String(80), default="Москва", index=True)
    venue: Mapped[str] = mapped_column(String(240))
    max_players: Mapped[int] = mapped_column(Integer, default=4)
    reserved_count: Mapped[int] = mapped_column(Integer, default=0)
    price: Mapped[float] = mapped_column(Float, default=0)
    experience: Mapped[str] = mapped_column(String(30), default="Любой")
    creator_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    club_id: Mapped[int | None] = mapped_column(ForeignKey("clubs.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    organizer: Mapped[User] = relationship(back_populates="games")
    registrations: Mapped[list["Registration"]] = relationship(back_populates="game", cascade="all, delete-orphan")


class Registration(Base):
    __tablename__ = "registrations"
    __table_args__ = (UniqueConstraint("user_id", "game_id", name="uq_user_game_registration"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    user: Mapped[User] = relationship(back_populates="registrations")
    game: Mapped[Game] = relationship(back_populates="registrations")
