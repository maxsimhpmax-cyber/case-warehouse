# This is a sample Python script.

# Press Shift+F10 to execute it or replace it with your code.
# Press Double Shift to search everywhere for classes, files, tool windows, actions, and settings.


def print_hi(name):
    # Use a breakpoint in the code line below to debug your script.
    print(f'Hi, {name}')  # Press Ctrl+F8 to toggle the breakpoint.


# Press the green button in the gutter to run the script.
if __name__ == '__main__':
    print_hi('PyCharm')

# See PyCharm help at https://www.jetbrains.com/help/pycharm/

import os
import hmac
import json
import hashlib
import time

from urllib.parse import parse_qsl

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
from aiogram import Bot

import database

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")

app = FastAPI(title="Telegram Case Warehouse API")

# Разрешаем Mini App обращаться к API.
# Позже ограничим список адресов нашим доменом.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Проверка подлинности Telegram initData
def verify_telegram_data(init_data: str):
    if not BOT_TOKEN or not init_data:
        raise HTTPException(401, "Telegram authentication required")

    try:
        data = dict(parse_qsl(init_data, keep_blank_values=True))
        received_hash = data.pop("hash", None)

        if not received_hash:
            raise ValueError("Missing hash")

        auth_date = int(data.get("auth_date", "0"))

        # Не принимаем устаревшие данные
        if time.time() - auth_date > 86400:
            raise ValueError("Expired initData")

        data_check_string = "\n".join(
            f"{key}={value}"
            for key, value in sorted(data.items())
        )

        secret_key = hmac.new(
            b"WebAppData",
            BOT_TOKEN.encode(),
            hashlib.sha256
        ).digest()

        calculated_hash = hmac.new(
            secret_key,
            data_check_string.encode(),
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(calculated_hash, received_hash):
            raise ValueError("Invalid signature")

        user = json.loads(data["user"])
        return user

    except Exception:
        raise HTTPException(401, "Invalid Telegram authentication")


# Проверяем, что пользователь состоит в указанной группе
async def check_group_access(chat_id: int, user_id: int):
    if not BOT_TOKEN:
        raise HTTPException(500, "Bot token is not configured")

    bot = Bot(token=BOT_TOKEN)

    try:
        member = await bot.get_chat_member(chat_id, user_id)

        if member.status in ("left", "kicked"):
            raise HTTPException(403, "You are not a group member")

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            403,
            "Cannot verify group membership. Check bot permissions."
        )
    finally:
        await bot.session.close()


# Общая проверка запросов
async def authorize(chat_id: int, init_data: str):
    user = verify_telegram_data(init_data)
    await check_group_access(chat_id, int(user["id"]))
    return user


# Модели запросов
class PlayerRequest(BaseModel):
    chat_id: int
    name: str


class QuantityRequest(BaseModel):
    chat_id: int
    case_id: int
    change: int


class PriceRequest(BaseModel):
    chat_id: int
    case_id: int
    price: float


class CaseRequest(BaseModel):
    chat_id: int
    player_id: int
    name: str


# Проверка базы при запуске сервера
@app.on_event("startup")
async def startup():
    await database.init_db()


@app.get("/")
async def home():
    return {"status": "ok", "message": "Case Warehouse API is running"}


# Получение игроков и их инвентаря
@app.get("/api/data")
async def get_data(
    chat_id: int,
    x_telegram_init_data: str = Header(default="")
):
    await authorize(chat_id, x_telegram_init_data)

    players = await database.get_group_data(chat_id)

    total_quantity = 0
    total_value = 0

    for player in players:
        for case in player["cases"]:
            total_quantity += case["quantity"]
            total_value += case["quantity"] * case["price"]

    return {
        "players": players,
        "total_quantity": total_quantity,
        "total_value": total_value
    }


# Добавление игрока
@app.post("/api/player")
async def create_player(
    request: PlayerRequest,
    x_telegram_init_data: str = Header(default="")
):
    await authorize(request.chat_id, x_telegram_init_data)

    name = request.name.strip()

    if not name or len(name) > 40:
        raise HTTPException(400, "Invalid player name")

    player_id = await database.add_player(
        request.chat_id,
        name
    )

    return {"success": True, "player_id": player_id}


# Изменение количества кейсов
@app.post("/api/quantity")
async def change_quantity(
    request: QuantityRequest,
    x_telegram_init_data: str = Header(default="")
):
    await authorize(request.chat_id, x_telegram_init_data)

    if request.change not in (-1, 1):
        raise HTTPException(400, "Change must be -1 or 1")

    players = await database.get_group_data(request.chat_id)

    valid_case = any(
        case["id"] == request.case_id
        for player in players
        for case in player["cases"]
    )

    if not valid_case:
        raise HTTPException(404, "Case not found")

    await database.update_quantity(
        request.case_id,
        request.change
    )

    return {"success": True}


# Изменение цены
@app.post("/api/price")
async def change_price(
    request: PriceRequest,
    x_telegram_init_data: str = Header(default="")
):
    await authorize(request.chat_id, x_telegram_init_data)

    if request.price < 0 or request.price > 1000000000:
        raise HTTPException(400, "Invalid price")

    players = await database.get_group_data(request.chat_id)

    valid_case = any(
        case["id"] == request.case_id
        for player in players
        for case in player["cases"]
    )

    if not valid_case:
        raise HTTPException(404, "Case not found")

    await database.set_price(
        request.case_id,
        request.price
    )

    return {"success": True}


# Добавление собственного кейса
@app.post("/api/case")
async def create_case(
    request: CaseRequest,
    x_telegram_init_data: str = Header(default="")
):
    await authorize(request.chat_id, x_telegram_init_data)

    name = request.name.strip()

    if not name or len(name) > 60:
        raise HTTPException(400, "Invalid case name")

    players = await database.get_group_data(request.chat_id)

    valid_player = any(
        player["id"] == request.player_id
        for player in players
    )

    if not valid_player:
        raise HTTPException(404, "Player not found")

    await database.add_case(request.player_id, name)

    return {"success": True}
