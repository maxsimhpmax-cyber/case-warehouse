
import asyncio
import os

from aiogram import Bot, Dispatcher, Router, F
from aiogram.filters import CommandStart
from aiogram.types import (
    Message,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    WebAppInfo,
    ChatMemberUpdated
)

from database import init_db, ensure_group

# Настройки
BOT_TOKEN = os.getenv("BOT_TOKEN")

# Пока временная ссылка.
# Позже заменим её на адрес нашего Mini App.
WEBAPP_URL = os.getenv(
    "WEBAPP_URL",
    "https://example.com"
)

router = Router()


# Кнопка открытия приложения
def get_app_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📦 Открыть склад кейсов",
                    web_app=WebAppInfo(url=WEBAPP_URL)
                )
            ]
        ]
    )


# Команда /start
@router.message(CommandStart())
async def start_handler(message: Message):

    # Работаем только с группами и личными чатами
    if message.chat.type in ("group", "supergroup"):
        await ensure_group(message.chat.id)

        await message.answer(
            "🎮 Добро пожаловать в склад кейсов!\n\n"
            "Здесь можно вести инвентарь игроков, "
            "указывать цены и считать общую стоимость.",
            reply_markup=get_app_keyboard()
        )
    else:
        await message.answer(
            "Привет! Добавь меня в свою группу, "
            "чтобы вести общий склад кейсов."
        )


# Реакция на добавление бота в группу
@router.my_chat_member()
async def bot_added(event: ChatMemberUpdated):

    if (
        event.chat.type in ("group", "supergroup")
        and event.new_chat_member.status in ("member", "administrator")
    ):
        await ensure_group(event.chat.id)

        await event.bot.send_message(
            chat_id=event.chat.id,
            text=(
                "🎮 Я готов вести склад кейсов!\n\n"
                "Нажми кнопку ниже, чтобы открыть приложение."
            ),
            reply_markup=get_app_keyboard()
        )


# Запуск бота
async def main():

    if not BOT_TOKEN:
        raise RuntimeError(
            "Не задан BOT_TOKEN! Настрой переменную окружения."
        )

    await init_db()

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()

    dp.include_router(router)

    print("Бот запускается...")

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
