import json
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from .models import Club, Game, User


def seed_demo_data(db: Session) -> None:
    if db.query(Club).count() == 0:
        db.add_all([
            Club(name="Игровая гостиная РУДН · демо", address="ул. Миклухо-Маклая, 6, Москва", city="Москва", description="Демонстрационная площадка пилота TableUp для встреч студентов и любителей настольных игр.", contacts="Контакт через организатора мероприятия", games=json.dumps(["Кооперативные игры", "Евроигры", "НРИ"], ensure_ascii=False)),
            Club(name="Кубик · демо-клуб", address="Москва, Юго-Западный округ", city="Москва", description="Пример клуба с открытыми игровыми столами и регулярными встречами.", contacts="club@example.com", games=json.dumps(["Стратегии", "Пати-игры"], ensure_ascii=False)),
            Club(name="Подземелье · демо-площадка", address="Москва, центр", city="Москва", description="Демонстрационная площадка для ваншотов и кампаний по НРИ.", contacts="@tableup_demo", games=json.dumps(["Dungeons & Dragons", "НРИ"], ensure_ascii=False)),
        ])
        db.flush()
    if db.query(Game).count() == 0:
        club_list = db.query(Club).order_by(Club.id).all()
        organizer = db.query(User).filter(User.telegram_id == -900001).first()
        if organizer is None:
            organizer = User(telegram_id=-900001, display_name="Команда TableUp", city="Москва", interests=json.dumps(["Настольные игры", "НРИ"], ensure_ascii=False), experience="Опытный", role="organizer")
            db.add(organizer)
            db.flush()
        now = datetime.now(timezone.utc)
        db.add_all([
            Game(title="Знакомство с настольными играми", description="Лёгкие правила, несколько коротких партий и знакомство с участниками. Подходит новичкам.", game_type="board", starts_at=now + timedelta(days=2), city="Москва", venue="РУДН, игровая гостиная (демо)", max_players=6, reserved_count=2, price=0, experience="Новичок", creator_user_id=organizer.id, club_id=club_list[0].id if club_list else None),
            Game(title="D&D: Тайна старого маяка", description="Одноразовое приключение для персонажей первого уровня. Персонажей и материалы предоставит мастер.", game_type="rpg", starts_at=now + timedelta(days=4), city="Москва", venue="Подземелье · демо-площадка", max_players=5, reserved_count=3, price=300, experience="Любой", creator_user_id=organizer.id, club_id=club_list[2].id if len(club_list) > 2 else None),
            Game(title="Крылья: спокойный вечер", description="Партия в семейную стратегию с объяснением правил перед началом.", game_type="board", starts_at=now + timedelta(days=6), city="Москва", venue="Кубик · демо-клуб", max_players=4, reserved_count=1, price=0, experience="Есть опыт", creator_user_id=organizer.id, club_id=club_list[1].id if len(club_list) > 1 else None),
        ])
    db.commit()
