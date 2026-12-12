from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from .models import Club, Game, GameTransition, Registration, User

DEMO_ORGANIZER_ID = -900001
DEMO_PLAYER_IDS = (-900101, -900102, -900103)


def get_or_create_demo_user(db: Session, telegram_id: int, display_name: str, role: str = "player") -> User:
    user = db.query(User).filter(User.telegram_id == telegram_id).first()
    if user is None:
        user = User(
            telegram_id=telegram_id,
            display_name=display_name,
            city="Москва",
            interests=["Настольные игры", "НРИ"],
            experience="Опытный",
            role=role,
            organizer_approved=role == "organizer",
            discoverable=False,
        )
        db.add(user)
        db.flush()
    return user


def seed_demo_data(db: Session) -> None:
    """Создаёт демо-клубы и игры. Записи участников реальные, поэтому счётчики мест согласованы."""
    if db.query(Club).count() == 0:
        db.add_all(
            [
                Club(
                    name="Игровая гостиная РУДН · демо",
                    address="ул. Миклухо-Маклая, 6, Москва",
                    city="Москва",
                    pilot_approved=True,
                    description="Демонстрационная площадка пилота TableUp для встреч студентов и любителей настольных игр.",
                    contacts="Контакт через организатора мероприятия",
                    games=["Кооперативные игры", "Евроигры", "НРИ"],
                ),
                Club(
                    name="Кубик · демо-клуб",
                    address="Москва, Юго-Западный округ",
                    city="Москва",
                    pilot_approved=True,
                    description="Пример клуба с открытыми игровыми столами и регулярными встречами.",
                    contacts="club@example.com",
                    games=["Стратегии", "Пати-игры"],
                ),
                Club(
                    name="Подземелье · демо-площадка",
                    address="Москва, центр",
                    city="Москва",
                    pilot_approved=True,
                    description="Демонстрационная площадка для ваншотов и кампаний по НРИ.",
                    contacts="@tableup_demo",
                    games=["Dungeons & Dragons", "НРИ"],
                ),
            ]
        )
        db.flush()
    if db.query(Game).count() == 0:
        clubs = db.query(Club).order_by(Club.id).all()
        organizer = get_or_create_demo_user(db, DEMO_ORGANIZER_ID, "Команда TableUp", role="organizer")
        players = [
            get_or_create_demo_user(db, telegram_id, f"Демо-игрок {index}")
            for index, telegram_id in enumerate(DEMO_PLAYER_IDS, start=1)
        ]
        now = datetime.now(UTC)
        demo_games = [
            (
                Game(
                    title="Знакомство с настольными играми",
                    description="Лёгкие правила, несколько коротких партий и знакомство с участниками. Подходит новичкам.",
                    game_type="board",
                    starts_at=now + timedelta(days=2),
                    city="Москва",
                    venue="РУДН, игровая гостиная (демо)",
                    max_players=6,
                    price=0,
                    experience="Новичок",
                    creator_user_id=organizer.id,
                    club_id=clubs[0].id if clubs else None,
                ),
                players[:2],
            ),
            (
                Game(
                    title="D&D: Тайна старого маяка",
                    description="Одноразовое приключение для персонажей первого уровня. Персонажей и материалы предоставит мастер.",
                    game_type="rpg",
                    starts_at=now + timedelta(days=4),
                    city="Москва",
                    venue="Подземелье · демо-площадка",
                    max_players=5,
                    price=300,
                    experience="Любой",
                    creator_user_id=organizer.id,
                    club_id=clubs[2].id if len(clubs) > 2 else None,
                ),
                players[:3],
            ),
            (
                Game(
                    title="Крылья: спокойный вечер",
                    description="Партия в семейную стратегию с объяснением правил перед началом.",
                    game_type="board",
                    starts_at=now + timedelta(days=6),
                    city="Москва",
                    venue="Кубик · демо-клуб",
                    max_players=4,
                    price=0,
                    experience="Есть опыт",
                    creator_user_id=organizer.id,
                    club_id=clubs[1].id if len(clubs) > 1 else None,
                ),
                players[:1],
            ),
        ]
        for game, participants in demo_games:
            game.registrations = [Registration(user_id=player.id) for player in participants]
            db.add(game)
            db.flush()
            db.add(GameTransition(game_id=game.id, status="published"))
            db.add_all(
                GameTransition(game_id=game.id, registration=registration, status="registered")
                for registration in game.registrations
            )
    db.commit()
