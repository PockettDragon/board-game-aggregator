import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo

from .config import settings


async def main() -> None:
    if not settings.bot_token:
        raise SystemExit("BOT_TOKEN не задан. Укажите токен в backend/.env")
    if not settings.webapp_url.startswith("https://"):
        raise SystemExit("WEBAPP_URL должен содержать публичный HTTPS URL Mini App")
    logging.basicConfig(level=logging.INFO)
    bot = Bot(token=settings.bot_token)
    dispatcher = Dispatcher()

    @dispatcher.message(CommandStart())
    async def start(message: Message):
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="Открыть TableUp", web_app=WebAppInfo(url=settings.webapp_url))]
            ]
        )
        await message.answer(
            "TableUp — найди компанию для настольной игры или НРИ. Открой приложение, чтобы посмотреть ближайшие встречи.",
            reply_markup=keyboard,
        )

    @dispatcher.message(Command("help"))
    async def help_command(message: Message):
        await message.answer("Используй кнопку «Открыть TableUp», чтобы найти игру, игроков или клуб.")

    try:
        await dispatcher.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
