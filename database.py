
import aiosqlite

DB_NAME = "cases.db"

# Список кейсов по умолчанию
DEFAULT_CASES = [
    "Форсаж",
    "Тёмные дела",
    "Велесова ночь",
    "Велесова Ночь 2",
    "Оперской",
    "Новогодний",
    "Рождественский экспресс",
    "Зимняя сказка",
    "Мандариновый",
    "Чёрное золото",
    "Охотничий",
    "Египетская сила",
    "Путь воина",
    "Пиратский",
    "Проклятие",
    "Проклятие Велеса",
    "Бандитский",
    "Клоунский",
    "Тихая роскошь"
]


# Создание таблиц базы данных
async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:

        await db.execute("""
            CREATE TABLE IF NOT EXISTS players (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                name TEXT NOT NULL
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS cases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                player_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                quantity INTEGER DEFAULT 0,
                price REAL DEFAULT 0,
                FOREIGN KEY (player_id)
                REFERENCES players(id),
                UNIQUE(player_id, name)
            )
        """)

        await db.commit()


# Создание нового игрока
async def add_player(chat_id, name):
    async with aiosqlite.connect(DB_NAME) as db:

        cursor = await db.execute(
            "INSERT INTO players (chat_id, name) VALUES (?, ?)",
            (chat_id, name)
        )

        player_id = cursor.lastrowid

        # Добавляем стандартные кейсы игроку
        for case_name in DEFAULT_CASES:
            await db.execute("""
                INSERT INTO cases
                (player_id, name, quantity, price)
                VALUES (?, ?, 0, 0)
            """, (player_id, case_name))

        await db.commit()

        return player_id


# Проверка группы и создание начальных игроков
async def ensure_group(chat_id):
    async with aiosqlite.connect(DB_NAME) as db:

        cursor = await db.execute(
            "SELECT id FROM players WHERE chat_id = ?",
            (chat_id,)
        )

        players = await cursor.fetchall()

    if not players:
        await add_player(chat_id, "Игрок 1")
        await add_player(chat_id, "Игрок 2")


# Получение всех игроков и их кейсов
async def get_group_data(chat_id):
    async with aiosqlite.connect(DB_NAME) as db:

        db.row_factory = aiosqlite.Row

        cursor = await db.execute(
            "SELECT * FROM players WHERE chat_id = ?",
            (chat_id,)
        )

        players = await cursor.fetchall()

        result = []

        for player in players:

            cursor = await db.execute(
                "SELECT * FROM cases WHERE player_id = ?",
                (player["id"],)
            )

            cases = await cursor.fetchall()

            result.append({
                "id": player["id"],
                "name": player["name"],
                "cases": [dict(case) for case in cases]
            })

        return result


# Изменение количества кейсов
async def update_quantity(case_id, change):
    async with aiosqlite.connect(DB_NAME) as db:

        await db.execute("""
            UPDATE cases
            SET quantity = MAX(0, quantity + ?)
            WHERE id = ?
        """, (change, case_id))

        await db.commit()


# Изменение цены кейса
async def set_price(case_id, price):
    async with aiosqlite.connect(DB_NAME) as db:

        await db.execute("""
            UPDATE cases
            SET price = ?
            WHERE id = ?
        """, (price, case_id))

        await db.commit()


# Добавление собственного кейса
async def add_case(player_id, case_name):
    async with aiosqlite.connect(DB_NAME) as db:

        await db.execute("""
            INSERT OR IGNORE INTO cases
            (player_id, name, quantity, price)
            VALUES (?, ?, 0, 0)
        """, (player_id, case_name))

        await db.commit()


# Переименование игрока
async def rename_player(player_id, new_name):
    async with aiosqlite.connect(DB_NAME) as db:

        await db.execute("""
            UPDATE players
            SET name = ?
            WHERE id = ?
        """, (new_name, player_id))

        await db.commit()
