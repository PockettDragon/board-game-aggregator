import asyncio
import logging
import re

from aiogram import Bot, Dispatcher, F, loggers
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import Message

from .auth import lock_user
from .config import settings
from .database import SessionLocal
from .links import secure_link
from .models import User
from .notifications import keyboard, save_access


def start_game(argument: str | None) -> int | None:
    match = re.fullmatch(r"(?:game_|g)([1-9][0-9]{0,15})(?:_(?:direct|rudn|club|other))?", argument or "")
    return int(match[1]) if match else None


def enable_delivery(telegram_id: int, factory=SessionLocal) -> None:
    # Do not create a profile solely because someone opened the bot.
    with factory.begin() as db:
        user = db.query(User).filter_by(telegram_id=telegram_id).first()
        if user:
            user = lock_user(db, user.id)
            if user.telegram_id == telegram_id and not user.blocked:
                save_access(db, user.id, True)


class TelegramLogRedaction(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = "Событие Telegram polling"
        record.args = ()
        record.exc_info = None
        record.exc_text = None
        return True


async def main() -> None:
    if not settings.bot_token:
        raise SystemExit("BOT_TOKEN не задан. Укажите токен в backend/.env")
    if not secure_link(settings.webapp_url):
        raise SystemExit("WEBAPP_URL должен содержать публичный HTTPS URL Mini App")
    logging.basicConfig(level=logging.INFO)
    for telegram_logger in (loggers.dispatcher, loggers.event):
        telegram_logger.addFilter(TelegramLogRedaction())
    bot = Bot(token=settings.bot_token)
    dispatcher = Dispatcher()

    @dispatcher.message(CommandStart(), F.chat.type == "private")
    async def start(message: Message, command: CommandObject):
        await asyncio.to_thread(enable_delivery, message.chat.id)
        await message.answer(
            "TableUp — найди компанию для настольной игры или НРИ. Здесь будут сообщения об изменениях встреч. Проверяй также карточку игры.",
            reply_markup=keyboard(start_game(command.args)),
        )

    @dispatcher.message(Command("help"))
    async def help_command(message: Message):
        await message.answer("Используй кнопку «Открыть TableUp», чтобы найти игру, игроков или клуб.")

    try:
        await dispatcher.start_polling(bot)
    except Exception:
        raise SystemExit("Не удалось запустить Telegram polling") from None
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
