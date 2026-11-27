from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from .config import settings


async def notify_organizer(telegram_id: int, game_title: str, player_name: str) -> None:
    if not settings.bot_token or telegram_id <= 0:
        return
    bot = Bot(token=settings.bot_token)
    try:
        await bot.send_message(telegram_id, "Новая запись в TableUp\n" f"Игра: {game_title}\n" f"Игрок: {player_name}")
    except TelegramAPIError:
        # The user must start the bot first. Notification failure does not undo registration.
        pass
    finally:
        await bot.session.close()
