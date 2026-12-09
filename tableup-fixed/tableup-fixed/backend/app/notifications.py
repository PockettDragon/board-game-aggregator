import logging

from aiogram import Bot

from .config import settings

logger = logging.getLogger(__name__)
_bot: Bot | None = None


def get_bot() -> Bot | None:
    """Один общий клиент Bot на процесс (а не новый на каждую запись)."""
    global _bot
    if not settings.bot_token:
        return None
    if _bot is None:
        _bot = Bot(token=settings.bot_token)
    return _bot


async def close_bot() -> None:
    global _bot
    if _bot is not None:
        await _bot.session.close()
        _bot = None


async def notify_organizer(telegram_id: int, game_title: str, player_name: str) -> None:
    """Уведомляет организатора. Вызывается как фоновая задача: сбой не влияет на запись."""
    bot = get_bot()
    if bot is None or telegram_id <= 0:
        return
    try:
        await bot.send_message(telegram_id, f"Новая запись в TableUp\nИгра: {game_title}\nИгрок: {player_name}")
    except Exception:  # организатор мог не запускать бота, возможны сетевые ошибки
        logger.warning("Не удалось отправить уведомление организатору %s", telegram_id, exc_info=True)
