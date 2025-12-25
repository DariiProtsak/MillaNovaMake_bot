import asyncio
import os

from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
import psycopg2
from dotenv import load_dotenv

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

load_dotenv()

bot = Bot(token=os.getenv("BOT_TOKEN"))
dp = Dispatcher()

# FastAPI app
app = FastAPI()

# Кеш: авторизовані користувачі (на час життя процесу)
AUTHORIZED_USERS = set()


def get_db_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")
    )


@dp.message(Command("start"))
async def start_handler(message: types.Message):
    user_id = message.from_user.id

    if user_id in AUTHORIZED_USERS:
        await show_main_menu(message)
        return

    await message.answer("🔑 Надішли id_collection (один раз для тебе):")


@dp.message()
async def check_collection_id(message: types.Message):
    user_id = message.from_user.id
    user_input = message.text.strip()

    if user_id in AUTHORIZED_USERS:
        await show_main_menu(message)
        return

    try:
        conn = get_db_connection()
        cur = conn.cursor()

        cur.execute(
            """
            SELECT id_collection
            FROM public.collection
            WHERE id_collection = %s
            """,
            (user_input,),
        )

        result = cur.fetchone()
        cur.close()
        conn.close()

        if result:
            AUTHORIZED_USERS.add(user_id)
            await show_main_menu(message)
        else:
            await message.answer("❌ id_collection не існує. Спробуй ще раз.")

    except Exception as e:
        await message.answer(f"❌ Помилка: {str(e)}")


async def show_main_menu(message: types.Message):
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🚀 Тест сценарій 1", callback_data="test1")],
            [InlineKeyboardButton(text="🚀 Тест сценарій 2", callback_data="test2")],
        ]
    )
    await message.answer("✅ Авторизація успішна!\nВибери дію:", reply_markup=keyboard)


# ---------- ЧАСТИНА ДЛЯ ВЕБХУКА ----------

@app.post("/webhook")
async def telegram_webhook(request: Request):
    """
    Цей ендпоінт буде викликати Telegram.
    """
    update_json = await request.json()
    update = types.Update(**update_json)
    await dp.feed_update(bot, update)
    return JSONResponse({"ok": True})


async def on_startup():
    """
    Викликається при старті: ставимо webhook.
    """
    webhook_url = os.getenv("WEBHOOK_URL")
    if not webhook_url:
        raise RuntimeError("WEBHOOK_URL не заданий в .env")

    # Скидаємо старий і ставимо новий webhook
    await bot.delete_webhook(drop_pending_updates=True)
    await bot.set_webhook(webhook_url)


def run():
    """
    Точка входу для запуску через: python bot.py
    """
    import uvicorn

    # Стартуємо асинхронний on_startup перед запуском сервера
    asyncio.run(on_startup())

    # Запускаємо FastAPI-сервер (порт можеш змінити за потреби)
    uvicorn.run("bot:app", host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    run()
