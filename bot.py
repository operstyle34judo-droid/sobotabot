import discord
from discord.ext import commands
from discord.ui import View, Button, Modal, TextInput, Select
import sqlite3
import time
import random
import os
import uuid

# ТОКЕН БЕРЁМ ИЗ ПЕРЕМЕННЫХ ОКРУЖЕНИЯы
TOKEN = os.environ.get('TOKEN')
if not TOKEN:
    print("❌ Токен не найден! Добавь его в переменные окружения.")
    exit(1)

PREFIX = '!'

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix=PREFIX, intents=intents)

conn = sqlite3.connect('economy.db')
cursor = conn.cursor()

# ===============================
# СОЗДАНИЕ ТАБЛИЦ
# ===============================

cursor.execute('''
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    balance INTEGER DEFAULT 0,
    warnings INTEGER DEFAULT 0,
    is_muted BOOLEAN DEFAULT 0
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS inventory (
    user_id INTEGER,
    item_name TEXT,
    quantity INTEGER DEFAULT 0,
    durability INTEGER DEFAULT -1,
    PRIMARY KEY (user_id, item_name)
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS shop (
    item_name TEXT PRIMARY KEY,
    price INTEGER,
    description TEXT DEFAULT ''
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS cooldowns (
    user_id INTEGER PRIMARY KEY,
    last_claim INTEGER DEFAULT 0,
    total_earned INTEGER DEFAULT 0
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS fishing_cooldowns (
    user_id INTEGER PRIMARY KEY,
    last_fish INTEGER DEFAULT 0,
    total_caught INTEGER DEFAULT 0,
    best_fish TEXT DEFAULT ''
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS mine_cooldowns (
    user_id INTEGER PRIMARY KEY,
    last_mine INTEGER DEFAULT 0,
    total_mined INTEGER DEFAULT 0,
    best_ore TEXT DEFAULT ''
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS hunting_cooldowns (
    user_id INTEGER PRIMARY KEY,
    last_hunt INTEGER DEFAULT 0,
    total_hunts INTEGER DEFAULT 0,
    best_trophy TEXT DEFAULT ''
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS hunting_weapons (
    user_id INTEGER,
    weapon_name TEXT,
    quality TEXT DEFAULT 'normal',
    durability INTEGER DEFAULT 100,
    bonus INTEGER DEFAULT 0,
    PRIMARY KEY (user_id, weapon_name)
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS hunting_camouflage (
    user_id INTEGER PRIMARY KEY,
    camouflage_type TEXT DEFAULT 'none',
    bonus INTEGER DEFAULT 0
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS crafting_recipes (
    recipe_id INTEGER PRIMARY KEY AUTOINCREMENT,
    result_item TEXT NOT NULL,
    result_quantity INTEGER DEFAULT 1,
    ingredient1 TEXT NOT NULL,
    ingredient1_qty INTEGER DEFAULT 1,
    ingredient2 TEXT DEFAULT NULL,
    ingredient2_qty INTEGER DEFAULT 0,
    ingredient3 TEXT DEFAULT NULL,
    ingredient3_qty INTEGER DEFAULT 0,
    ingredient4 TEXT DEFAULT NULL,
    ingredient4_qty INTEGER DEFAULT 0,
    description TEXT DEFAULT ''
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS marriages (
    marriage_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user1_id INTEGER NOT NULL,
    user2_id INTEGER NOT NULL,
    marriage_date INTEGER DEFAULT 0,
    love_points INTEGER DEFAULT 0,
    status TEXT DEFAULT 'active'
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS marriage_rings (
    user_id INTEGER PRIMARY KEY,
    ring_type TEXT DEFAULT 'bronze',
    ring_bonus INTEGER DEFAULT 0
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS marriage_proposals (
    proposal_id INTEGER PRIMARY KEY AUTOINCREMENT,
    from_user INTEGER NOT NULL,
    to_user INTEGER NOT NULL,
    proposal_date INTEGER DEFAULT 0,
    status TEXT DEFAULT 'pending'
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS marriage_gifts (
    gift_id INTEGER PRIMARY KEY AUTOINCREMENT,
    from_user INTEGER NOT NULL,
    to_user INTEGER NOT NULL,
    marriage_id INTEGER,
    gift_type TEXT,
    gift_value INTEGER DEFAULT 0,
    gift_date INTEGER DEFAULT 0
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS blackjack_games (
    user_id INTEGER PRIMARY KEY,
    bet INTEGER,
    player_hand TEXT,
    dealer_hand TEXT,
    game_state TEXT DEFAULT 'waiting'
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS slot_cooldowns (
    user_id INTEGER PRIMARY KEY,
    last_spin INTEGER DEFAULT 0
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS casino_stats (
    user_id INTEGER PRIMARY KEY,
    total_bet INTEGER DEFAULT 0,
    total_won INTEGER DEFAULT 0,
    biggest_win INTEGER DEFAULT 0
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS divorce_stats (
    user_id INTEGER PRIMARY KEY,
    divorces INTEGER DEFAULT 0
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS auction (
    item_id INTEGER PRIMARY KEY AUTOINCREMENT,
    seller_id INTEGER NOT NULL,
    item_name TEXT NOT NULL,
    quantity INTEGER DEFAULT 1,
    price INTEGER NOT NULL,
    listed_at INTEGER DEFAULT 0
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS moderators (
    user_id INTEGER PRIMARY KEY,
    guild_id INTEGER,
    added_by INTEGER,
    added_at INTEGER DEFAULT 0
)
''')

conn.commit()

try:
    cursor.execute('ALTER TABLE shop ADD COLUMN description TEXT DEFAULT ""')
except:
    pass
try:
    cursor.execute('ALTER TABLE inventory ADD COLUMN durability INTEGER DEFAULT -1')
except:
    pass
conn.commit()

# ===============================
# ОСНОВНЫЕ ФУНКЦИИ
# ===============================

def get_balance(user_id):
    cursor.execute('SELECT balance FROM users WHERE user_id = ?', (user_id,))
    res = cursor.fetchone()
    if res:
        return res[0]
    cursor.execute('INSERT INTO users (user_id, balance) VALUES (?, 0)', (user_id,))
    conn.commit()
    return 0

def set_balance(user_id, amount):
    cursor.execute('UPDATE users SET balance = ? WHERE user_id = ?', (amount, user_id))
    conn.commit()

def get_inventory(user_id):
    cursor.execute('SELECT item_name, quantity, durability FROM inventory WHERE user_id = ?', (user_id,))
    return cursor.fetchall()

def add_item_to_inventory(user_id, item_name, quantity=1, durability=-1):
    cursor.execute('''
        INSERT INTO inventory (user_id, item_name, quantity, durability)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(user_id, item_name)
        DO UPDATE SET quantity = quantity + ?
    ''', (user_id, item_name, quantity, durability, quantity))
    conn.commit()

def remove_item_from_inventory(user_id, item_name, quantity=1):
    cursor.execute('SELECT quantity FROM inventory WHERE user_id = ? AND item_name = ?', (user_id, item_name))
    res = cursor.fetchone()
    if res and res[0] >= quantity:
        new_qty = res[0] - quantity
        if new_qty == 0:
            cursor.execute('DELETE FROM inventory WHERE user_id = ? AND item_name = ?', (user_id, item_name))
        else:
            cursor.execute('UPDATE inventory SET quantity = ? WHERE user_id = ? AND item_name = ?', (new_qty, user_id, item_name))
        conn.commit()
        return True
    return False

def has_item(user_id, item_name):
    cursor.execute('SELECT quantity FROM inventory WHERE user_id = ? AND item_name = ?', (user_id, item_name))
    res = cursor.fetchone()
    return res and res[0] > 0

def get_item_quantity(user_id, item_name):
    cursor.execute('SELECT quantity FROM inventory WHERE user_id = ? AND item_name = ?', (user_id, item_name))
    res = cursor.fetchone()
    return res[0] if res else 0

def get_item_durability(user_id, item_name):
    cursor.execute('SELECT durability FROM inventory WHERE user_id = ? AND item_name = ?', (user_id, item_name))
    res = cursor.fetchone()
    return res[0] if res else -1

def reduce_durability(user_id, item_name, amount=1):
    cursor.execute('SELECT durability, quantity FROM inventory WHERE user_id = ? AND item_name = ?', (user_id, item_name))
    res = cursor.fetchone()
    if not res:
        return False
    durability, quantity = res
    if durability == -1:
        return True
    new_durability = durability - amount
    if new_durability <= 0:
        new_quantity = quantity - 1
        if new_quantity <= 0:
            cursor.execute('DELETE FROM inventory WHERE user_id = ? AND item_name = ?', (user_id, item_name))
        else:
            cursor.execute('UPDATE inventory SET quantity = ?, durability = ? WHERE user_id = ? AND item_name = ?', 
                         (new_quantity, -1, user_id, item_name))
        conn.commit()
        return True
    cursor.execute('UPDATE inventory SET durability = ? WHERE user_id = ? AND item_name = ?', 
                 (new_durability, user_id, item_name))
    conn.commit()
    return True

def add_weapon_bonus(user_id, weapon_name, bonus):
    cursor.execute('UPDATE hunting_weapons SET bonus = bonus + ? WHERE user_id = ? AND weapon_name = ?',
                   (bonus, user_id, weapon_name))
    conn.commit()

def get_weapon_bonus(user_id, weapon_name):
    cursor.execute('SELECT bonus FROM hunting_weapons WHERE user_id = ? AND weapon_name = ?', (user_id, weapon_name))
    res = cursor.fetchone()
    return res[0] if res else 0

def add_rod_bonus(user_id, rod_name, bonus):
    cursor.execute('UPDATE inventory SET durability = durability + ? WHERE user_id = ? AND item_name = ?',
                   (bonus, user_id, rod_name))
    conn.commit()

def add_pickaxe_bonus(user_id, pickaxe_name, bonus):
    cursor.execute('UPDATE inventory SET durability = durability + ? WHERE user_id = ? AND item_name = ?',
                   (bonus, user_id, pickaxe_name))
    conn.commit()

@bot.event
async def on_ready():
    print(f'✅ Бот {bot.user} запущен!')
    await bot.change_presence(activity=discord.Game(name='🏠 Хижина Соболя'))

# ===============================
# ДАННЫЕ ДЛЯ MINDUSTRY ПРЕДМЕТОВ
# ===============================

MINDUSTRY_ITEMS = {
    'Медь': {'value': 5, 'desc': 'Базовый металл для крафта'},
    'Свинец': {'value': 4, 'desc': 'Тяжёлый металл для защиты'},
    'Графит': {'value': 8, 'desc': 'Проводник тепла и электричества'},
    'Титан': {'value': 15, 'desc': 'Прочный металл для оружия'},
    'Торий': {'value': 30, 'desc': 'Редкий радиоактивный металл'},
    'Кремний': {'value': 10, 'desc': 'Основа для электроники'},
    'Пласталь': {'value': 25, 'desc': 'Сплав пластика и металла'},
    'Сплав Surge': {'value': 50, 'desc': 'Мощный сплав для оружия'},
    'Фазовый текстурный': {'value': 40, 'desc': 'Загадочный материал'}
}

MINDUSTRY_RECIPES = {
    'Сплав Surge': {
        'ingredients': {'Медь': 3, 'Свинец': 2, 'Титан': 1, 'Кремний': 2},
        'quantity': 1,
        'desc': 'Мощный сплав для оружия и инструментов'
    },
    'Пласталь': {
        'ingredients': {'Графит': 2, 'Кремний': 1, 'Титан': 1},
        'quantity': 2,
        'desc': 'Прочный пластиковый сплав'
    },
    'Фазовый текстурный': {
        'ingredients': {'Торий': 2, 'Сплав Surge': 1, 'Кремний': 3},
        'quantity': 1,
        'desc': 'Загадочный материал для улучшений',
        'chance': 60
    }
}

# ===============================
# КРАФТ РЕЦЕПТЫ ДЛЯ БОНУСОВ
# ===============================

BONUS_RECIPES = {
    'Отвёртка инженера': {
        'ingredients': {'Медь': 10, 'Сплав Surge': 2, 'Кремний': 5},
        'quantity': 1,
        'desc': 'Улучшает все инструменты на +5 прочности',
        'bonus_type': 'all',
        'bonus_value': 5
    },
    'Напильник мастера': {
        'ingredients': {'Титан': 8, 'Сплав Surge': 3, 'Графит': 5},
        'quantity': 1,
        'desc': 'Улучшает кирки на +10 прочности',
        'bonus_type': 'pickaxe',
        'bonus_value': 10
    },
    'Масло для удочек': {
        'ingredients': {'Графит': 5, 'Кремний': 3, 'Медь': 4},
        'quantity': 1,
        'desc': 'Улучшает удочки на +8 прочности',
        'bonus_type': 'rod',
        'bonus_value': 8
    },
    'Полировочный камень': {
        'ingredients': {'Торий': 3, 'Сплав Surge': 1, 'Кремний': 4},
        'quantity': 1,
        'desc': 'Улучшает оружие на +5% урона',
        'bonus_type': 'weapon',
        'bonus_value': 5
    },
    'Кузнечный молот': {
        'ingredients': {'Титан': 12, 'Сплав Surge': 4, 'Пласталь': 3},
        'quantity': 1,
        'desc': 'Улучшает всё оружие на +10% урона',
        'bonus_type': 'weapon_all',
        'bonus_value': 10
    }
}

# ===============================
# ДАННЫЕ ДЛЯ РЫБАЛКИ
# ===============================

ROD_RARITIES = {
    'Обычная удочка': {'price': 100, 'tier': 1, 'desc': 'Простая удочка', 'durability': 40},
    'Необычная удочка': {'price': 300, 'tier': 2, 'desc': 'Улучшенная удочка', 'durability': 80},
    'Редкая удочка': {'price': 800, 'tier': 3, 'desc': 'Профессиональная удочка', 'durability': 120},
    'Супер-редкая удочка': {'price': 2000, 'tier': 4, 'desc': 'Элитная удочка', 'durability': 400},
    'Эпическая удочка': {'price': 5000, 'tier': 5, 'desc': 'Легендарная удочка', 'durability': 700},
    'Мифическая удочка': {'price': 12000, 'tier': 6, 'desc': 'Мифическая удочка', 'durability': 1300},
    'Легендарная удочка': {'price': 30000, 'tier': 7, 'desc': 'Божественная удочка', 'durability': -1},
    'Трофейная удочка': {'price': 75000, 'tier': 8, 'desc': 'Удочка для легенд', 'durability': -1}
}

FISH = [
    {'name': 'Окунь', 'rarity': 'Обычная', 'value': 2, 'tier': 1, 'desc': 'Популярная рыба'},
    {'name': 'Плотва', 'rarity': 'Обычная', 'value': 2, 'tier': 1, 'desc': 'Неприхотливая рыба'},
    {'name': 'Карась', 'rarity': 'Обычная', 'value': 1, 'tier': 1, 'desc': 'Живучая рыба'},
    {'name': 'Линь', 'rarity': 'Обычная', 'value': 3, 'tier': 1, 'desc': 'Ценная рыба'},
    {'name': 'Судак', 'rarity': 'Необычная', 'value': 5, 'tier': 2, 'desc': 'Хищная рыба'},
    {'name': 'Щука', 'rarity': 'Необычная', 'value': 6, 'tier': 2, 'desc': 'Опасный хищник'},
    {'name': 'Лещ', 'rarity': 'Необычная', 'value': 4, 'tier': 2, 'desc': 'Крупная рыба'},
    {'name': 'Сазан', 'rarity': 'Редкая', 'value': 10, 'tier': 3, 'desc': 'Престижная рыба'},
    {'name': 'Форель', 'rarity': 'Редкая', 'value': 12, 'tier': 3, 'desc': 'Деликатесная рыба'},
    {'name': 'Осётр', 'rarity': 'Супер-редкая', 'value': 25, 'tier': 4, 'desc': 'Царская рыба'},
    {'name': 'Сом-гигант', 'rarity': 'Эпическая', 'value': 40, 'tier': 5, 'desc': 'Речной монстр'},
    {'name': 'Золотая форель', 'rarity': 'Мифическая', 'value': 100, 'tier': 6, 'desc': 'Мифическая рыба'},
    {'name': 'Рыба-меч', 'rarity': 'Легендарная', 'value': 250, 'tier': 7, 'desc': 'Легендарный улов'},
    {'name': 'Золотая рыбка', 'rarity': 'Трофейная', 'value': 1000, 'tier': 8, 'desc': 'Исполняет желания'},
    {'name': 'Старый сапог', 'rarity': 'Мусор', 'value': 1, 'tier': 0, 'desc': 'Ну и улов...'},
]

def get_fish_with_rod(rod_name):
    rod_tier = ROD_RARITIES.get(rod_name, {'tier': 1})['tier']
    min_tier = max(0, rod_tier - 2)
    max_tier = min(8, rod_tier + 1)
    available_fish = [f for f in FISH if min_tier <= f['tier'] <= max_tier]
    if not available_fish:
        available_fish = FISH
    weights = []
    for fish in available_fish:
        tier_diff = abs(fish['tier'] - rod_tier)
        weight = 10 - tier_diff * 2
        if fish['tier'] == 0:
            weight = 2
        weights.append(max(1, weight))
    return random.choices(available_fish, weights=weights, k=1)[0]

def get_user_rods(user_id):
    rods = []
    for rod_name in ROD_RARITIES.keys():
        if has_item(user_id, rod_name):
            durability = get_item_durability(user_id, rod_name)
            if durability == -1 or durability > 0:
                rods.append(rod_name)
    return rods

# ===============================
# ДАННЫЕ ДЛЯ ШАХТЫ
# ===============================

PICKAXE_RARITIES = {
    'Обычная кирка': {'price': 150, 'tier': 1, 'desc': 'Простая кирка', 'durability': 50},
    'Необычная кирка': {'price': 400, 'tier': 2, 'desc': 'Укреплённая кирка', 'durability': 100},
    'Редкая кирка': {'price': 1000, 'tier': 3, 'desc': 'Профессиональная кирка', 'durability': 150},
    'Супер-редкая кирка': {'price': 2500, 'tier': 4, 'desc': 'Элитная кирка', 'durability': 500},
    'Эпическая кирка': {'price': 6000, 'tier': 5, 'desc': 'Кирка легенд', 'durability': 800},
    'Мифическая кирка': {'price': 14000, 'tier': 6, 'desc': 'Мифическая кирка', 'durability': -1},
    'Легендарная кирка': {'price': 35000, 'tier': 7, 'desc': 'Кирка богов', 'durability': -1},
    'Трофейная кирка': {'price': 85000, 'tier': 8, 'desc': 'Ультимативная кирка', 'durability': -1}
}

ORES = [
    {'name': 'Уголь', 'rarity': 'Обычная', 'value': 3, 'tier': 1, 'desc': 'Чёрное золото'},
    {'name': 'Медь', 'rarity': 'Обычная', 'value': 4, 'tier': 1, 'desc': 'Популярный металл'},
    {'name': 'Железо', 'rarity': 'Обычная', 'value': 5, 'tier': 1, 'desc': 'Основа цивилизации'},
    {'name': 'Серебро', 'rarity': 'Необычная', 'value': 8, 'tier': 2, 'desc': 'Благородный металл'},
    {'name': 'Золото', 'rarity': 'Необычная', 'value': 10, 'tier': 2, 'desc': 'Царь металлов'},
    {'name': 'Платина', 'rarity': 'Необычная', 'value': 12, 'tier': 2, 'desc': 'Редкий металл'},
    {'name': 'Рубин', 'rarity': 'Редкая', 'value': 20, 'tier': 3, 'desc': 'Красный камень'},
    {'name': 'Сапфир', 'rarity': 'Редкая', 'value': 22, 'tier': 3, 'desc': 'Синий камень'},
    {'name': 'Изумруд', 'rarity': 'Редкая', 'value': 25, 'tier': 3, 'desc': 'Зелёный камень'},
    {'name': 'Алмаз', 'rarity': 'Супер-редкая', 'value': 40, 'tier': 4, 'desc': 'Король камней'},
    {'name': 'Кварц', 'rarity': 'Эпическая', 'value': 60, 'tier': 5, 'desc': 'Магический камень'},
    {'name': 'Мифрил', 'rarity': 'Мифическая', 'value': 120, 'tier': 6, 'desc': 'Легчайший металл'},
    {'name': 'Адамантий', 'rarity': 'Легендарная', 'value': 300, 'tier': 7, 'desc': 'Непробиваемый металл'},
    {'name': 'Звёздный камень', 'rarity': 'Трофейная', 'value': 600, 'tier': 8, 'desc': 'Космическая сила'},
    {'name': 'Камень', 'rarity': 'Мусор', 'value': 1, 'tier': 0, 'desc': 'Обычный камень'},
]

def get_ore_with_pickaxe(pickaxe_name):
    pickaxe_tier = PICKAXE_RARITIES.get(pickaxe_name, {'tier': 1})['tier']
    min_tier = max(0, pickaxe_tier - 2)
    max_tier = min(8, pickaxe_tier + 1)
    available_ores = [o for o in ORES if min_tier <= o['tier'] <= max_tier]
    if not available_ores:
        available_ores = ORES
    weights = []
    for ore in available_ores:
        tier_diff = abs(ore['tier'] - pickaxe_tier)
        weight = 10 - tier_diff * 2
        if ore['tier'] == 0:
            weight = 2
        weights.append(max(1, weight))
    return random.choices(available_ores, weights=weights, k=1)[0]

def get_user_pickaxes(user_id):
    pickaxes = []
    for pickaxe_name in PICKAXE_RARITIES.keys():
        if has_item(user_id, pickaxe_name):
            durability = get_item_durability(user_id, pickaxe_name)
            if durability == -1 or durability > 0:
                pickaxes.append(pickaxe_name)
    return pickaxes

# ===============================
# ДАННЫЕ ДЛЯ ОХОТЫ
# ===============================

HUNTING_WEAPONS = {
    'Револьвер Marsel': {'price': 15000, 'class': 'Норма', 'class_tier': 1, 'target': ['маленькие'], 'desc': 'Надёжный револьвер', 'emoji': '🔫'},
    'Револьвер Magnum': {'price': 25000, 'class': 'Норма', 'class_tier': 1, 'target': ['средние'], 'desc': 'Мощный револьвер', 'emoji': '🔫'},
    'Ружьё Sobol Lemest': {'price': 45000, 'class': 'Прекрасно', 'class_tier': 2, 'target': ['маленькие', 'средние'], 'desc': 'Универсальное ружьё', 'emoji': '🔫'},
    'Винтовка Model Z': {'price': 55000, 'class': 'Прекрасно', 'class_tier': 2, 'target': ['маленькие', 'средние'], 'desc': 'Точная винтовка', 'emoji': '🎯'},
    'Винтовка Model X': {'price': 80000, 'class': 'Отлично', 'class_tier': 3, 'target': ['средние'], 'desc': 'Элитная винтовка', 'emoji': '🎯'},
    'Винтовка Oul Spring': {'price': 120000, 'class': 'Великолепно', 'class_tier': 4, 'target': ['средние', 'высокие'], 'desc': 'Легендарная винтовка', 'emoji': '🏹'},
    'Винтовка Oul Small': {'price': 100000, 'class': 'Великолепно', 'class_tier': 4, 'target': ['маленькие'], 'desc': 'Специализированная винтовка', 'emoji': '🏹'},
    'Винтовка Sobol Rifle': {'price': 200000, 'class': 'Трофейно', 'class_tier': 5, 'target': ['маленькие', 'средние', 'высокие'], 'desc': 'Королевская винтовка', 'emoji': '👑'}
}

CAMOUFLAGE_TYPES = {
    'none': {'name': 'Без камуфляжа', 'bonus': 0, 'price': 0, 'emoji': '👤', 'desc': 'Обычная одежда'},
    'forest': {'name': '🌲 Лесной', 'bonus': 5, 'price': 5000, 'emoji': '🌲', 'desc': 'Для леса'},
    'snow': {'name': '❄️ Зимний', 'bonus': 5, 'price': 5000, 'emoji': '❄️', 'desc': 'Для снега'},
    'desert': {'name': '🏜️ Пустынный', 'bonus': 5, 'price': 5000, 'emoji': '🏜️', 'desc': 'Для пустыни'},
    'night': {'name': '🌙 Ночной', 'bonus': 8, 'price': 10000, 'emoji': '🌙', 'desc': 'Для ночи'},
    'elite': {'name': '⭐ Элитный', 'bonus': 12, 'price': 20000, 'emoji': '⭐', 'desc': 'Высокий класс'},
    'legendary': {'name': '👑 Легендарный', 'bonus': 20, 'price': 50000, 'emoji': '👑', 'desc': 'Легендарный камуфляж'}
}

CLEANING_KITS = {
    'standard': {'name': '🧽 Стандартный', 'price': 3000, 'repair': 20, 'emoji': '🧽', 'desc': 'Обычный набор'},
    'professional': {'name': '🔧 Профессиональный', 'price': 8000, 'repair': 50, 'emoji': '🔧', 'desc': 'Проф набор'},
    'elite': {'name': '💎 Элитный', 'price': 20000, 'repair': 100, 'emoji': '💎', 'desc': 'Элитный набор'}
}

ANIMALS = {
    'Заяц': {'tier': 1, 'class': 'маленькие', 'bronze': 50, 'silver': 100, 'gold': 200, 'diamond': 500, 'desc': 'Быстрый зверёк'},
    'Лиса': {'tier': 2, 'class': 'маленькие', 'bronze': 80, 'silver': 150, 'gold': 300, 'diamond': 800, 'desc': 'Хитрая красавица'},
    'Олень': {'tier': 3, 'class': 'средние', 'bronze': 150, 'silver': 300, 'gold': 600, 'diamond': 1500, 'desc': 'Благородный зверь'},
    'Кабан': {'tier': 4, 'class': 'средние', 'bronze': 200, 'silver': 400, 'gold': 800, 'diamond': 2000, 'desc': 'Опасный противник'},
    'Волк': {'tier': 5, 'class': 'высокие', 'bronze': 300, 'silver': 600, 'gold': 1200, 'diamond': 3000, 'desc': 'Хитрый хищник'},
    'Медведь': {'tier': 6, 'class': 'высокие', 'bronze': 400, 'silver': 800, 'gold': 1600, 'diamond': 4000, 'desc': 'Гроза лесов'},
    'Лось': {'tier': 7, 'class': 'высокие', 'bronze': 500, 'silver': 1000, 'gold': 2000, 'diamond': 5000, 'desc': 'Король лесов'},
}

WEAPON_QUALITY = {
    'poor': {'name': 'Плохое', 'multiplier': 0.7, 'break_chance': 15, 'emoji': '🔴', 'desc': 'Плохое качество'},
    'normal': {'name': 'Нормальное', 'multiplier': 1.0, 'break_chance': 3, 'emoji': '🟡', 'desc': 'Среднее качество'},
    'factory': {'name': 'С завода', 'multiplier': 1.3, 'break_chance': 1, 'emoji': '🟢', 'desc': 'Высшее качество'}
}

def get_trophy_quality(weapon_class_tier, weapon_bonus):
    base_roll = random.randint(1, 100)
    bonus = weapon_class_tier * 5 + weapon_bonus
    roll = base_roll + bonus
    if roll <= 30: return 'bronze'
    elif roll <= 55: return 'silver'
    elif roll <= 80: return 'gold'
    else: return 'diamond'

def get_animal_for_weapon(weapon_name, camo_bonus, weapon_class_tier, weapon_bonus):
    targets = HUNTING_WEAPONS[weapon_name]['target']
    available = [n for n, d in ANIMALS.items() if d['class'] in targets]
    if not available:
        available = list(ANIMALS.keys())
    weights = []
    for animal in available:
        tier = ANIMALS[animal]['tier']
        weight = 10 - tier + camo_bonus // 5 + weapon_class_tier * 2 + weapon_bonus // 5
        weights.append(max(1, weight))
    return random.choices(available, weights=weights, k=1)[0]

def get_weapon_quality(user_id, weapon_name):
    cursor.execute('SELECT quality, durability, bonus FROM hunting_weapons WHERE user_id = ? AND weapon_name = ?', (user_id, weapon_name))
    res = cursor.fetchone()
    return res if res else ('normal', 100, 0)

def update_weapon_quality(user_id, weapon_name, quality, durability):
    cursor.execute('''
        INSERT INTO hunting_weapons (user_id, weapon_name, quality, durability)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(user_id, weapon_name)
        DO UPDATE SET quality = ?, durability = ?
    ''', (user_id, weapon_name, quality, durability, quality, durability))
    conn.commit()

def get_camouflage(user_id):
    cursor.execute('SELECT camouflage_type, bonus FROM hunting_camouflage WHERE user_id = ?', (user_id,))
    res = cursor.fetchone()
    return res if res else ('none', 0)

def update_camouflage(user_id, camo_type):
    bonus = CAMOUFLAGE_TYPES[camo_type]['bonus']
    cursor.execute('''
        INSERT INTO hunting_camouflage (user_id, camouflage_type, bonus)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id)
        DO UPDATE SET camouflage_type = ?, bonus = ?
    ''', (user_id, camo_type, bonus, camo_type, bonus))
    conn.commit()

def get_user_hunting_weapons(user_id):
    cursor.execute('SELECT weapon_name, durability, bonus FROM hunting_weapons WHERE user_id = ? AND durability > 0 ORDER BY durability DESC', (user_id,))
    return cursor.fetchall()

def get_all_recipes():
    cursor.execute('SELECT * FROM crafting_recipes')
    return cursor.fetchall()

def get_recipe_by_id(recipe_id):
    cursor.execute('SELECT * FROM crafting_recipes WHERE recipe_id = ?', (recipe_id,))
    return cursor.fetchone()

def delete_recipe(recipe_id):
    cursor.execute('DELETE FROM crafting_recipes WHERE recipe_id = ?', (recipe_id,))
    conn.commit()
    return cursor.rowcount > 0

def craft_item(user_id, recipe_id):
    recipe = get_recipe_by_id(recipe_id)
    if not recipe:
        return False, "❌ Рецепт не найден!"
    
    ingredients = []
    for i in range(3, 11, 2):
        if recipe[i] and recipe[i+1] > 0:
            ingredients.append((recipe[i], recipe[i+1]))
    
    for name, qty in ingredients:
        cursor.execute('SELECT quantity FROM inventory WHERE user_id = ? AND item_name = ?', (user_id, name))
        res = cursor.fetchone()
        if not res or res[0] < qty:
            return False, f"❌ Не хватает {name}! Нужно: {qty}, есть: {res[0] if res else 0}"
    
    for name, qty in ingredients:
        remove_item_from_inventory(user_id, name, qty)
    
    add_item_to_inventory(user_id, recipe[1], recipe[2])
    return True, f"✅ Скрафтил {recipe[1]} x{recipe[2]}!"

def get_scrap_from_field():
    all_items = []
    for item in SCRAP_ITEMS:
        all_items.append({'name': item['name'], 'value': item['value'], 'desc': item['desc'], 'type': 'scrap'})
    for item in ELECTRONICS_ITEMS:
        all_items.append({'name': item['name'], 'value': item['value'], 'desc': item['desc'], 'type': 'electronics'})
    for item in RARE_COINS:
        all_items.append({'name': item['name'], 'value': item['value'], 'desc': item['desc'], 'type': 'coin'})
    
    roll = random.randint(1, 100)
    if roll <= 50:
        return random.choice(all_items[:len(SCRAP_ITEMS)])
    elif roll <= 80:
        return random.choice(all_items[len(SCRAP_ITEMS):len(SCRAP_ITEMS)+len(ELECTRONICS_ITEMS)])
    else:
        return random.choice(all_items[len(SCRAP_ITEMS)+len(ELECTRONICS_ITEMS):])

SCRAP_ITEMS = [
    {'name': 'Ржавый болт', 'value': 3, 'desc': 'Старый болт'},
    {'name': 'Гнутая гайка', 'value': 2, 'desc': 'Погнутая гайка'},
    {'name': 'Обрывок провода', 'value': 5, 'desc': 'Медный провод'},
    {'name': 'Старая батарейка', 'value': 6, 'desc': 'Разряженная батарейка'},
    {'name': 'Ржавый гвоздь', 'value': 2, 'desc': 'Простой гвоздь'},
    {'name': 'Медная трубка', 'value': 8, 'desc': 'Медная трубка'},
    {'name': 'Алюминиевая банка', 'value': 3, 'desc': 'Смятая банка'},
    {'name': 'Старый подшипник', 'value': 4, 'desc': 'Ржавый подшипник'},
]

ELECTRONICS_ITEMS = [
    {'name': 'Плата компьютера', 'value': 20, 'desc': 'Старая плата'},
    {'name': 'Микропроцессор', 'value': 30, 'desc': 'Старый процессор'},
    {'name': 'Модуль памяти', 'value': 25, 'desc': 'Планка памяти'},
    {'name': 'Блок питания', 'value': 22, 'desc': 'Старый блок питания'},
    {'name': 'Жесткий диск', 'value': 28, 'desc': 'Старый HDD'},
    {'name': 'Материнская плата', 'value': 35, 'desc': 'Старая материнка'},
]

RARE_COINS = [
    {'name': 'Советская монета 1924', 'value': 60, 'desc': 'Редкая монета СССР'},
    {'name': 'Монета Петра I', 'value': 120, 'desc': 'Старинная монета'},
    {'name': 'Золотая монета', 'value': 250, 'desc': 'Золотая монета'},
    {'name': 'Серебряный рубль', 'value': 100, 'desc': 'Серебряный рубль'},
    {'name': 'Медная монета 1886', 'value': 40, 'desc': 'Старая медная монета'},
]

# ===============================
# КРАФТ РЕЦЕПТЫ
# ===============================

CRAFT_RECIPES = {
    'Компонент металлоискателя': {
        'ingredients': {'Железо': 2, 'Компонент электроники': 20},
        'quantity': 1,
        'desc': 'Компонент для крафта металлоискателя'
    },
    'Металлоискатель': {
        'ingredients': {'Компонент металлоискателя': 3},
        'quantity': 1,
        'desc': 'Металлоискатель для поиска сокровищ',
        'chance': 50
    },
    'Удочка рыбака Анида': {
        'ingredients': {
            'Обычная удочка': 1,
            'Необычная удочка': 1,
            'Редкая удочка': 1,
            'Супер-редкая удочка': 1,
            'Эпическая удочка': 1,
            'Мифическая удочка': 1,
            'Легендарная удочка': 1,
            'Трофейная удочка': 1,
            'Окунь': 1,
            'Плотва': 1,
            'Карась': 1,
            'Линь': 1,
            'Судак': 1,
            'Щука': 1,
            'Лещ': 1,
            'Сазан': 1,
            'Форель': 1,
            'Осётр': 1,
            'Сом-гигант': 1,
            'Золотая форель': 1,
            'Рыба-меч': 1,
            'Золотая рыбка': 1,
        },
        'quantity': 1,
        'desc': 'Легендарная удочка рыбака Анида',
        'chance': 50,
        'price': 1000000
    }
}

def check_craft(user_id, recipe_name):
    recipe = CRAFT_RECIPES.get(recipe_name)
    if not recipe:
        return False, "❌ Рецепт не найден!"
    
    if recipe_name == 'Удочка рыбака Анида':
        bal = get_balance(user_id)
        if bal < recipe['price']:
            return False, f"❌ Нужно {recipe['price']} монет! У тебя {bal}"
    
    for item, qty in recipe['ingredients'].items():
        if get_item_quantity(user_id, item) < qty:
            return False, f"❌ Не хватает {item}! Нужно: {qty}, есть: {get_item_quantity(user_id, item)}"
    
    return True, "✅ Все ингредиенты есть!"

def do_craft(user_id, recipe_name):
    recipe = CRAFT_RECIPES.get(recipe_name)
    if not recipe:
        return False, "❌ Рецепт не найден!"
    
    if 'chance' in recipe:
        if random.randint(1, 100) > recipe['chance']:
            for item, qty in recipe['ingredients'].items():
                remove_item_from_inventory(user_id, item, qty)
            if recipe_name == 'Удочка рыбака Анида':
                set_balance(user_id, get_balance(user_id) - recipe['price'])
            return False, f"❌ Крафт провалился! Ингредиенты сгорели. Шанс был {recipe['chance']}%"
    
    for item, qty in recipe['ingredients'].items():
        remove_item_from_inventory(user_id, item, qty)
    
    if recipe_name == 'Удочка рыбака Анида':
        set_balance(user_id, get_balance(user_id) - recipe['price'])
    
    add_item_to_inventory(user_id, recipe_name, recipe['quantity'])
    return True, f"✅ Крафт успешен! Получено: {recipe_name} x{recipe['quantity']}"

# ===============================
# ФУНКЦИИ ДЛЯ СВАДЕБ
# ===============================

RING_TYPES = {
    'bronze': {'name': '🥉 Бронзовое', 'bonus': 1, 'price': 500, 'desc': 'Скромное кольцо'},
    'silver': {'name': '🥈 Серебряное', 'bonus': 2, 'price': 1500, 'desc': 'Красивое кольцо'},
    'gold': {'name': '🥇 Золотое', 'bonus': 3, 'price': 5000, 'desc': 'Золотое кольцо'},
    'platinum': {'name': '💎 Платиновое', 'bonus': 5, 'price': 15000, 'desc': 'Платиновое кольцо'},
    'diamond': {'name': '💍 Бриллиантовое', 'bonus': 8, 'price': 50000, 'desc': 'Бриллиантовое кольцо'},
    'legendary': {'name': '👑 Легендарное', 'bonus': 15, 'price': 150000, 'desc': 'Легендарное кольцо'}
}

def is_married(user_id):
    cursor.execute('SELECT marriage_id FROM marriages WHERE (user1_id = ? OR user2_id = ?) AND status = "active"', (user_id, user_id))
    return cursor.fetchone() is not None

def get_marriage(user_id):
    cursor.execute('SELECT * FROM marriages WHERE (user1_id = ? OR user2_id = ?) AND status = "active"', (user_id, user_id))
    return cursor.fetchone()

def get_partner(user_id):
    marriage = get_marriage(user_id)
    if not marriage:
        return None
    return marriage[2] if marriage[1] == user_id else marriage[1]

def get_marriage_ring(user_id):
    cursor.execute('SELECT ring_type, ring_bonus FROM marriage_rings WHERE user_id = ?', (user_id,))
    res = cursor.fetchone()
    return {'type': res[0], 'bonus': res[1]} if res else {'type': 'bronze', 'bonus': 0}

def update_marriage_ring(user_id, ring_type):
    bonus = RING_TYPES[ring_type]['bonus']
    cursor.execute('''
        INSERT INTO marriage_rings (user_id, ring_type, ring_bonus) VALUES (?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET ring_type = ?, ring_bonus = ?
    ''', (user_id, ring_type, bonus, ring_type, bonus))
    conn.commit()

def get_love_points(user_id):
    marriage = get_marriage(user_id)
    return marriage[4] if marriage else 0

def add_love_points(user_id, points):
    marriage = get_marriage(user_id)
    if not marriage:
        return False
    cursor.execute('UPDATE marriages SET love_points = love_points + ? WHERE marriage_id = ?', (points, marriage[0]))
    conn.commit()
    return True

def get_marriage_duration(user_id):
    marriage = get_marriage(user_id)
    return int(time.time()) - marriage[3] if marriage else 0

def divorce(user_id):
    marriage = get_marriage(user_id)
    if not marriage:
        return False, "Вы не состоите в браке!"
    cursor.execute('UPDATE marriages SET status = "divorced" WHERE marriage_id = ?', (marriage[0],))
    conn.commit()
    return True, "💔 Брак расторгнут!"

# ===============================
# ФУНКЦИИ ДЛЯ АУКЦИОНА
# ===============================

def list_auction_item(user_id, item_name, quantity, price):
    if get_item_quantity(user_id, item_name) < quantity:
        return False, "❌ У тебя нет столько предметов!"
    remove_item_from_inventory(user_id, item_name, quantity)
    cursor.execute('''
        INSERT INTO auction (seller_id, item_name, quantity, price, listed_at)
        VALUES (?, ?, ?, ?, ?)
    ''', (user_id, item_name, quantity, price, int(time.time())))
    conn.commit()
    return True, f"✅ {item_name} x{quantity} выставлен на аукцион за {price} монет!"

def buy_auction_item(user_id, item_id):
    cursor.execute('SELECT seller_id, item_name, quantity, price FROM auction WHERE item_id = ?', (item_id,))
    item = cursor.fetchone()
    if not item:
        return False, "❌ Товар не найден!"
    seller_id, item_name, quantity, price = item
    if seller_id == user_id:
        return False, "❌ Нельзя купить свой товар!"
    bal = get_balance(user_id)
    if bal < price:
        return False, f"❌ Не хватает монет! Нужно {price}"
    set_balance(user_id, bal - price)
    set_balance(seller_id, get_balance(seller_id) + price)
    add_item_to_inventory(user_id, item_name, quantity)
    cursor.execute('DELETE FROM auction WHERE item_id = ?', (item_id,))
    conn.commit()
    return True, f"✅ Ты купил {item_name} x{quantity} за {price} монет!"

def remove_auction_item(user_id, item_id):
    cursor.execute('SELECT seller_id FROM auction WHERE item_id = ?', (item_id,))
    res = cursor.fetchone()
    if not res:
        return False, "❌ Товар не найден!"
    if res[0] != user_id:
        return False, "❌ Это не твой товар!"
    cursor.execute('SELECT item_name, quantity FROM auction WHERE item_id = ?', (item_id,))
    item = cursor.fetchone()
    add_item_to_inventory(user_id, item[0], item[1])
    cursor.execute('DELETE FROM auction WHERE item_id = ?', (item_id,))
    conn.commit()
    return True, f"✅ Товар снят с аукциона!"

def get_auction_items():
    cursor.execute('SELECT item_id, seller_id, item_name, quantity, price FROM auction ORDER BY listed_at DESC')
    return cursor.fetchall()

# ===============================
# БАЗОВЫЙ VIEW
# ===============================

class BaseView(View):
    def __init__(self, user_id, timeout=600):
        super().__init__(timeout=timeout)
        self.user_id = user_id
        self.message = None
        self._custom_id_counter = 0

    def gen_id(self):
        self._custom_id_counter += 1
        return f"btn_{self._custom_id_counter}_{uuid.uuid4().hex[:6]}"

    async def interaction_check(self, interaction):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message('❌ Это меню не для тебя!', ephemeral=True)
            return False
        return True

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        try:
            if self.message:
                await self.message.edit(view=self)
        except:
            pass

# Меню

class MainMenuView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=600)

    @discord.ui.button(label='💰 Баланс', style=discord.ButtonStyle.green, row=0)
    async def balance_button(self, interaction, button):
        try:
            bal = get_balance(self.user_id)
            embed = discord.Embed(
                title='💰 ТВОЙ БАЛАНС',
                description=f'У тебя **{bal}** монет 💰\n\nПродолжай зарабатывать!',
                color=discord.Color.green()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
        except:
            pass

    @discord.ui.button(label='🎣 Рыбалка', style=discord.ButtonStyle.blurple, row=0)
    async def fishing_button(self, interaction, button):
        try:
            embed = discord.Embed(
                title='🎣 РЫБАЛКА',
                description='Лови рыбу! 🐟\n\n⏳ Кулдаун: 20 секунд\n🎣 Нужна удочка\n💰 Чем лучше удочка - тем ценнее рыба',
                color=discord.Color.blue()
            )
            await interaction.response.edit_message(embed=embed, view=FishingView(self.user_id))
        except:
            pass

    @discord.ui.button(label='⛏️ Шахта', style=discord.ButtonStyle.blurple, row=0)
    async def mine_button(self, interaction, button):
        try:
            embed = discord.Embed(
                title='⛏️ ШАХТА',
                description='Добывай руду! 💎\n\n⏳ Кулдаун: 1 минута\n⛏️ Нужна кирка\n💰 Чем лучше кирка - тем ценнее руда',
                color=discord.Color.gold()
            )
            await interaction.response.edit_message(embed=embed, view=MineView(self.user_id))
        except:
            pass

    @discord.ui.button(label='🏹 Охота', style=discord.ButtonStyle.blurple, row=0)
    async def hunting_button(self, interaction, button):
        try:
            embed = discord.Embed(
                title='🏹 ОХОТА',
                description='Охотись на дичь! 🏆\n\n⏳ Кулдаун: 15 минут\n🔫 Нужно оружие\n⭐ Чем выше класс - тем лучше трофеи!',
                color=discord.Color.green()
            )
            await interaction.response.edit_message(embed=embed, view=HuntingMainView(self.user_id))
        except:
            pass

    @discord.ui.button(label='🔍 Металлоискатель', style=discord.ButtonStyle.blurple, row=1)
    async def metal_button(self, interaction, button):
        try:
            embed = discord.Embed(
                title='🔍 МЕТАЛЛОИСКАТЕЛЬ',
                description='Ищи сокровища! 🏗️\n\n⏳ Кулдаун: 2 минуты\n🔍 Нужен металлоискатель (скрафтить)\n💰 Прибыльнее рыбалки и шахты!',
                color=discord.Color.gold()
            )
            await interaction.response.edit_message(embed=embed, view=MetalDetectorView(self.user_id))
        except:
            pass

    @discord.ui.button(label='💍 Свадьба', style=discord.ButtonStyle.blurple, row=1)
    async def marriage_button(self, interaction, button):
        try:
            embed = discord.Embed(
                title='💍 СВАДЕБНАЯ СИСТЕМА',
                description='Найди свою любовь! 💕\n\n💕 Предложить брак\n💍 Купить кольцо\n🎁 Подарить подарок\n💔 Развод',
                color=discord.Color.pink()
            )
            await interaction.response.edit_message(embed=embed, view=MarriageMainView(self.user_id))
        except:
            pass

    @discord.ui.button(label='🏪 Магазин', style=discord.ButtonStyle.blurple, row=1)
    async def shop_button(self, interaction, button):
        try:
            embed = discord.Embed(
                title='🛒 МАГАЗИН',
                description='Покупай нужные предметы! 📦\n\n🎣 Удочки\n⛏️ Кирки\n🔫 Оружие\n🎨 Камуфляжи\n🔧 Наборы для чистки',
                color=discord.Color.blue()
            )
            await interaction.response.edit_message(embed=embed, view=ShopView(self.user_id))
        except:
            pass

    @discord.ui.button(label='🎒 Инвентарь', style=discord.ButtonStyle.gray, row=1)
    async def inventory_button(self, interaction, button):
        try:
            embed = discord.Embed(
                title='🎒 ИНВЕНТАРЬ',
                description='Все твои предметы! 📦\n\n📋 Выбери предмет для просмотра',
                color=discord.Color.blue()
            )
            await interaction.response.edit_message(embed=embed, view=InventoryView(self.user_id))
        except:
            pass

    @discord.ui.button(label='🔨 Крафтинг', style=discord.ButtonStyle.gray, row=2)
    async def crafting_button(self, interaction, button):
        try:
            embed = discord.Embed(
                title='🔨 КРАФТИНГ',
                description='Создавай легендарные предметы! 🔧\n\n🔩 Компонент металлоискателя\n🔍 Металлоискатель (50%)\n🎣 Удочка рыбака Анида (50%, 1M)\n🛠️ Бонусные предметы',
                color=discord.Color.orange()
            )
            await interaction.response.edit_message(embed=embed, view=CraftingView(self.user_id))
        except:
            pass

    @discord.ui.button(label='🏪 Аукцион', style=discord.ButtonStyle.blurple, row=2)
    async def auction_button(self, interaction, button):
        try:
            embed = discord.Embed(
                title='🏪 АУКЦИОН',
                description='Продавай и покупай предметы! 💰\n\n📦 Выставить товар\n🛒 Купить товар\n🗑️ Снять свой товар',
                color=discord.Color.purple()
            )
            await interaction.response.edit_message(embed=embed, view=AuctionView(self.user_id))
        except:
            pass
            
    @discord.ui.button(label='🏭 Завод', style=discord.ButtonStyle.gray, row=2)
    async def factory_button(self, interaction, button):
        try:
            embed = discord.Embed(
                title='🏭 ЗАВОД',
                description='Работай и получай доход! 🔧\n\n⏳ Кулдаун: 30 секунд\n💰 Зарплата: 20-60 монет\n📈 Пассивный доход',
                color=discord.Color.blue()
            )
            await interaction.response.edit_message(embed=embed, view=FactoryView(self.user_id))
        except:
            pass

    @discord.ui.button(label='🎰 Казино', style=discord.ButtonStyle.blurple, row=2)
    async def casino_button(self, interaction, button):
        try:
            embed = discord.Embed(
                title='🎰 КАЗИНО',
                description='Рискни и выиграй! 🎲\n\n🎰 Слоты — x3-x10\n♠️ Блэкджек — x2\n🎯 Рулетка — x2/x36\n🎲 Крэпс — x2',
                color=discord.Color.gold()
            )
            await interaction.response.edit_message(embed=embed, view=CasinoView(self.user_id))
        except:
            pass

    @discord.ui.button(label='🏆 Топы', style=discord.ButtonStyle.blurple, row=2)
    async def top_button(self, interaction, button):
        try:
            embed = discord.Embed(
                title='🏆 ТОПЫ',
                description='Кто самый крутой? 📊\n\n💰 Богатство\n🎣 Рыбалка\n⛏️ Шахта\n🏹 Охота\n🎰 Казино',
                color=discord.Color.gold()
            )
            await interaction.response.edit_message(embed=embed, view=TopView(self.user_id))
        except:
            pass

    @discord.ui.button(label='💸 Передать', style=discord.ButtonStyle.gray, row=3)
    async def transfer_button(self, interaction, button):
        try:
            embed = discord.Embed(
                title='💸 ПЕРЕДАТЬ МОНЕТЫ',
                description='Делись богатством! 💎\n\nКоманда: `!передать @пользователь сумма`\nПример: `!передать @Имя 100`',
                color=discord.Color.blue()
            )
            await interaction.response.edit_message(embed=embed, view=TransferView(self.user_id))
        except:
            pass

    # ====== КНОПКА АДМИН (ПРАВИЛЬНО ВНУТРИ КЛАССА!) ======
    @discord.ui.button(label='⚙️ Админ', style=discord.ButtonStyle.danger, row=3)
    async def admin_button(self, interaction, button):
        try:
            is_admin = interaction.user.guild_permissions.administrator
            is_mod = False
            try:
                is_mod = is_moderator(interaction.user.id, interaction.guild.id)
            except:
                pass
            
            if is_admin or is_mod:
                embed = discord.Embed(
                    title='⚙️ АДМИН-МЕНЮ',
                    description='Управление ботом ⚙️\n\n'
                                '🔨 Модерация\n'
                                '🎙️ Голосовые каналы\n'
                                '⚠️ Предупреждения\n'
                                '👑 Управление модераторами\n'
                                '💰 Экономика\n'
                                '🗑️ Вайп',
                    color=discord.Color.red()
                )
                await interaction.response.edit_message(embed=embed, view=AdminMenuView(self.user_id))
            else:
                await interaction.response.send_message('❌ Нет прав! (нужен админ или модератор)', ephemeral=True)
        except Exception as e:
            print(f"Ошибка admin_button: {e}")
            await interaction.response.send_message('❌ Ошибка открытия админ-меню!', ephemeral=True)

# ===============================
# FISHING VIEW
# ===============================

class FishingView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=600)

    @discord.ui.button(label='🎣 Ловить рыбу', style=discord.ButtonStyle.green, custom_id='fish_btn')
    async def fish_button(self, interaction, button):
        try:
            user_id = self.user_id
            rods = get_user_rods(user_id)
            
            if not rods:
                embed = discord.Embed(title='❌ НЕТ УДОЧКИ', description='Купи удочку в магазине! 🎣', color=discord.Color.red())
                await interaction.response.edit_message(embed=embed, view=self)
                return
            
            cursor.execute('SELECT last_fish FROM fishing_cooldowns WHERE user_id = ?', (user_id,))
            res = cursor.fetchone()
            now = int(time.time())
            
            if res and now - res[0] < 20:
                rem = 20 - (now - res[0])
                await interaction.response.edit_message(content=f'⏳ Подожди **{rem} сек**', view=self)
                return
            
            embed = discord.Embed(title='🎣 ВЫБЕРИ УДОЧКУ', description='💡 Чем лучше удочка - тем ценнее рыба!', color=discord.Color.blue())
            
            options = []
            for rod in rods:
                dur = get_item_durability(user_id, rod)
                tier = ROD_RARITIES[rod]['tier']
                label = f'{rod} (Тир {tier})'
                if dur != -1:
                    label += f' 🔧{dur}'
                options.append(discord.SelectOption(label=label[:100], value=rod, description=f'Прочность: {dur if dur != -1 else "∞"}', emoji='🎣'))
            
            select = Select(placeholder='🎣 Выбери удочку', min_values=1, max_values=1, options=options[:25])
            
            async def select_callback(interaction):
                rod_name = interaction.data['values'][0]
                await self.fish_with_rod(interaction, rod_name)
            
            select.callback = select_callback
            
            self.clear_items()
            self.add_item(select)
            back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id=self.gen_id())
            back.callback = self.back_callback
            self.add_item(back)
            
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Ошибка: {e}")

    async def fish_with_rod(self, interaction, rod_name):
        try:
            user_id = self.user_id
            
            if get_item_durability(user_id, rod_name) == 0:
                await interaction.response.edit_message(content=f'❌ {rod_name} сломалась!', view=self)
                return
            
            reduce_durability(user_id, rod_name, 1)
            fish = get_fish_with_rod(rod_name)
            add_item_to_inventory(user_id, fish['name'], 1)
            
            now = int(time.time())
            cursor.execute('UPDATE fishing_cooldowns SET last_fish = ? WHERE user_id = ?', (now, user_id))
            conn.commit()
            
            rarity_emojis = {'Мусор': '🗑️', 'Обычная': '🐟', 'Необычная': '🐠', 'Редкая': '🐡', 'Супер-редкая': '🐋', 'Эпическая': '🐉', 'Мифическая': '🌟', 'Легендарная': '💫', 'Трофейная': '🏆'}
            
            embed = discord.Embed(title='🎣 РЕЗУЛЬТАТ', description=f'{rarity_emojis.get(fish["rarity"], "🐟")} Ты поймал **{fish["name"]}**!', color=discord.Color.blue())
            embed.add_field(name='🎣 Удочка', value=rod_name, inline=True)
            embed.add_field(name='📊 Редкость', value=fish["rarity"], inline=True)
            embed.add_field(name='💰 Цена', value=f'{fish["value"]} монет', inline=True)
            embed.set_footer(text='⏳ Следующая через 20 секунд')
            
            self.clear_items()
            fish_btn = Button(label='🎣 Ловить рыбу', style=discord.ButtonStyle.green, custom_id=self.gen_id())
            fish_btn.callback = self.fish_button
            self.add_item(fish_btn)
            back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id=self.gen_id())
            back.callback = self.back_callback
            self.add_item(back)
            
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Ошибка: {e}")

    async def back_callback(self, interaction):
        embed = discord.Embed(
            title='🎣 РЫБАЛКА',
            description='Лови рыбу! 🐟\n\n⏳ Кулдаун: 20 секунд\n🎣 Нужна удочка\n💰 Чем лучше удочка - тем ценнее рыба',
            color=discord.Color.blue()
        )
        self.clear_items()
        fish_btn = Button(label='🎣 Ловить рыбу', style=discord.ButtonStyle.green, custom_id=self.gen_id())
        fish_btn.callback = self.fish_button
        self.add_item(fish_btn)
        back = Button(label='🔙 В меню', style=discord.ButtonStyle.red, custom_id=self.gen_id())
        back.callback = self.back_to_menu
        self.add_item(back)
        await interaction.response.edit_message(embed=embed, view=self)

    async def back_to_menu(self, interaction):
        await interaction.response.edit_message(content='🏠 **ГЛАВНОЕ МЕНЮ**', view=MainMenuView(self.user_id))

# ===============================
# MINE VIEW
# ===============================

class MineView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=600)

    @discord.ui.button(label='⛏️ Копать', style=discord.ButtonStyle.green, custom_id='mine_btn')
    async def mine_button(self, interaction, button):
        try:
            user_id = self.user_id
            pickaxes = get_user_pickaxes(user_id)
            
            if not pickaxes:
                embed = discord.Embed(title='❌ НЕТ КИРКИ', description='Купи кирку в магазине! ⛏️', color=discord.Color.red())
                await interaction.response.edit_message(embed=embed, view=self)
                return
            
            cursor.execute('SELECT last_mine FROM mine_cooldowns WHERE user_id = ?', (user_id,))
            res = cursor.fetchone()
            now = int(time.time())
            
            if res and now - res[0] < 60:
                rem = 60 - (now - res[0])
                await interaction.response.edit_message(content=f'⏳ Подожди **{rem} сек**', view=self)
                return
            
            embed = discord.Embed(title='⛏️ ВЫБЕРИ КИРКУ', description='💡 Чем лучше кирка - тем ценнее руда!', color=discord.Color.gold())
            
            options = []
            for pick in pickaxes:
                dur = get_item_durability(user_id, pick)
                tier = PICKAXE_RARITIES[pick]['tier']
                label = f'{pick} (Тир {tier})'
                if dur != -1:
                    label += f' 🔧{dur}'
                options.append(discord.SelectOption(label=label[:100], value=pick, description=f'Прочность: {dur if dur != -1 else "∞"}', emoji='⛏️'))
            
            select = Select(placeholder='⛏️ Выбери кирку', min_values=1, max_values=1, options=options[:25])
            
            async def select_callback(interaction):
                pick_name = interaction.data['values'][0]
                await self.mine_with_pickaxe(interaction, pick_name)
            
            select.callback = select_callback
            
            self.clear_items()
            self.add_item(select)
            back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id=self.gen_id())
            back.callback = self.back_callback
            self.add_item(back)
            
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Ошибка: {e}")

    async def mine_with_pickaxe(self, interaction, pick_name):
        try:
            user_id = self.user_id
            
            if get_item_durability(user_id, pick_name) == 0:
                await interaction.response.edit_message(content=f'❌ {pick_name} сломалась!', view=self)
                return
            
            reduce_durability(user_id, pick_name, 1)
            count = random.randint(1, 5)
            ores = []
            for _ in range(count):
                ore = get_ore_with_pickaxe(pick_name)
                ores.append(ore)
                add_item_to_inventory(user_id, ore['name'], 1)
            
            now = int(time.time())
            cursor.execute('UPDATE mine_cooldowns SET last_mine = ? WHERE user_id = ?', (now, user_id))
            conn.commit()
            
            rarity_emojis = {'Мусор': '🗑️', 'Обычная': '🪨', 'Необычная': '💎', 'Редкая': '🔮', 'Супер-редкая': '💠', 'Эпическая': '⚡', 'Мифическая': '🌟', 'Легендарная': '💫', 'Трофейная': '🏆'}
            
            embed = discord.Embed(title='⛏️ РЕЗУЛЬТАТ', color=discord.Color.gold())
            desc = f"⛏️ **{pick_name}**\n\n"
            for ore in ores:
                desc += f"{rarity_emojis.get(ore['rarity'], '🪨')} **{ore['name']}** ({ore['rarity']})\n"
                desc += f"  💰 Цена: {ore['value']} монет\n"
            embed.description = desc
            total = sum(o['value'] for o in ores)
            embed.add_field(name='💰 Общая ценность', value=f'{total} монет', inline=True)
            embed.add_field(name='📦 Всего предметов', value=f'{len(ores)} шт.', inline=True)
            embed.set_footer(text='⏳ Следующая добыча через 1 минуту')
            
            self.clear_items()
            mine_btn = Button(label='⛏️ Копать', style=discord.ButtonStyle.green, custom_id=self.gen_id())
            mine_btn.callback = self.mine_button
            self.add_item(mine_btn)
            back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id=self.gen_id())
            back.callback = self.back_callback
            self.add_item(back)
            
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Ошибка: {e}")

    async def back_callback(self, interaction):
        embed = discord.Embed(
            title='⛏️ ШАХТА',
            description='Добывай руду! 💎\n\n⏳ Кулдаун: 1 минута\n⛏️ Нужна кирка\n💰 Чем лучше кирка - тем ценнее руда',
            color=discord.Color.gold()
        )
        self.clear_items()
        mine_btn = Button(label='⛏️ Копать', style=discord.ButtonStyle.green, custom_id=self.gen_id())
        mine_btn.callback = self.mine_button
        self.add_item(mine_btn)
        back = Button(label='🔙 В меню', style=discord.ButtonStyle.red, custom_id=self.gen_id())
        back.callback = self.back_to_menu
        self.add_item(back)
        await interaction.response.edit_message(embed=embed, view=self)

    async def back_to_menu(self, interaction):
        await interaction.response.edit_message(content='🏠 **ГЛАВНОЕ МЕНЮ**', view=MainMenuView(self.user_id))

# ===============================
# HUNTING VIEW
# ===============================

class HuntingMainView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=600)

    @discord.ui.button(label='🏹 Пойти на охоту', style=discord.ButtonStyle.green, custom_id='hunt_btn')
    async def hunt_button(self, interaction, button):
        try:
            user_id = self.user_id
            weapons = get_user_hunting_weapons(user_id)
            
            if not weapons:
                embed = discord.Embed(title='❌ НЕТ ОРУЖИЯ', description='Купи оружие в магазине! 🔫', color=discord.Color.red())
                await interaction.response.edit_message(embed=embed, view=self)
                return
            
            cursor.execute('SELECT last_hunt FROM hunting_cooldowns WHERE user_id = ?', (user_id,))
            res = cursor.fetchone()
            now = int(time.time())
            
            if res and now - res[0] < 900:
                rem = 900 - (now - res[0])
                m, s = rem // 60, rem % 60
                await interaction.response.edit_message(content=f'⏳ Подожди **{m} мин {s} сек**', view=self)
                return
            
            embed = discord.Embed(
                title='🏹 ВЫБЕРИ ОРУЖИЕ',
                description='📊 Классы: ⭐ Трофейно > 💫 Великолепно > ⚡ Отлично > 🔥 Прекрасно > 💪 Норма\n\n💡 Чем выше класс - тем лучше трофеи!',
                color=discord.Color.green()
            )
            
            options = []
            for wname, dur, bonus in weapons:
                if dur <= 0:
                    continue
                weapon_data = HUNTING_WEAPONS[wname]
                class_tier = weapon_data['class_tier']
                class_emoji = ['', '💪', '🔥', '⚡', '💫', '⭐'][class_tier]
                label = f'{class_emoji} {wname} ({weapon_data["class"]})'
                if bonus > 0:
                    label += f' [+{bonus}%]'
                options.append(discord.SelectOption(label=label[:100], value=wname, description=f'Прочность: {dur}%', emoji=weapon_data['emoji']))
            
            if not options:
                await interaction.response.edit_message(content='❌ Всё оружие сломано!', view=self)
                return
            
            select = Select(placeholder='🏹 Выбери оружие', min_values=1, max_values=1, options=options[:25])
            
            async def select_callback(interaction):
                weapon = interaction.data['values'][0]
                await self.hunt_with_weapon(interaction, weapon)
            
            select.callback = select_callback
            
            self.clear_items()
            self.add_item(select)
            back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id=self.gen_id())
            back.callback = self.back_callback
            self.add_item(back)
            
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Ошибка: {e}")

    async def hunt_with_weapon(self, interaction, weapon):
        try:
            user_id = self.user_id
            
            quality, durability, bonus = get_weapon_quality(user_id, weapon)
            if quality == 'poor' and durability <= 0:
                await interaction.response.edit_message(content=f'❌ {weapon} сломалось!', view=self)
                return
            
            camo_type, camo_bonus = get_camouflage(user_id)
            weapon_class_tier = HUNTING_WEAPONS[weapon]['class_tier']
            
            animal = get_animal_for_weapon(weapon, camo_bonus, weapon_class_tier, bonus)
            trophy = get_trophy_quality(weapon_class_tier, bonus)
            value = ANIMALS[animal][trophy]
            
            if camo_bonus > 0 and random.randint(1, 100) <= camo_bonus:
                trophy_rank = ['bronze', 'silver', 'gold', 'diamond']
                idx = trophy_rank.index(trophy)
                if idx < 3:
                    trophy = trophy_rank[idx + 1]
                    value = ANIMALS[animal][trophy]
            
            quality_mult = WEAPON_QUALITY[quality]['multiplier']
            final_value = int(value * quality_mult)
            
            new_durability = durability - random.randint(1, 3)
            if new_durability < 0:
                new_durability = 0
            
            if quality == 'poor' and random.randint(1, 100) <= 15:
                new_durability = 0
            
            update_weapon_quality(user_id, weapon, quality, new_durability)
            add_item_to_inventory(user_id, f"{animal} ({trophy.capitalize()})", 1)
            
            now = int(time.time())
            cursor.execute('UPDATE hunting_cooldowns SET last_hunt = ? WHERE user_id = ?', (now, user_id))
            conn.commit()
            
            trophy_emojis = {'bronze': '🥉', 'silver': '🥈', 'gold': '🥇', 'diamond': '💎'}
            quality_emojis = {'poor': '🔴', 'normal': '🟡', 'factory': '🟢'}
            class_emojis = ['', '💪', '🔥', '⚡', '💫', '⭐']
            
            embed = discord.Embed(title='🏹 РЕЗУЛЬТАТ', color=discord.Color.gold())
            desc = f'🔫 **{weapon}** {class_emojis[HUNTING_WEAPONS[weapon]["class_tier"]]} {HUNTING_WEAPONS[weapon]["class"]}\n'
            desc += f'🔧 {quality_emojis[quality]} {WEAPON_QUALITY[quality]["name"]}\n'
            desc += f'🎯 **{animal}** — {ANIMALS[animal]["desc"]}\n'
            desc += f'🏆 {trophy_emojis[trophy]} **{trophy.capitalize()}**\n'
            desc += f'💰 Ценность: **{final_value}** монет'
            if bonus > 0:
                desc += f'\n✨ Бонус оружия: +{bonus}%'
            embed.description = desc
            
            if camo_type != 'none':
                embed.add_field(name='🎨 Камуфляж', value=f'{CAMOUFLAGE_TYPES[camo_type]["name"]} (+{camo_bonus}%)', inline=True)
            embed.add_field(name='🔧 Прочность', value=f'{new_durability}%', inline=True)
            embed.set_footer(text='⏳ Следующая через 15 минут')
            
            self.clear_items()
            hunt_btn = Button(label='🏹 Пойти на охоту', style=discord.ButtonStyle.green, custom_id=self.gen_id())
            hunt_btn.callback = self.hunt_button
            self.add_item(hunt_btn)
            back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id=self.gen_id())
            back.callback = self.back_callback
            self.add_item(back)
            
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Ошибка: {e}")

    async def back_callback(self, interaction):
        embed = discord.Embed(
            title='🏹 ОХОТА',
            description='Охотись на дичь! 🏆\n\n⏳ Кулдаун: 15 минут\n🔫 Нужно оружие\n⭐ Чем выше класс - тем лучше трофеи!',
            color=discord.Color.green()
        )
        self.clear_items()
        hunt_btn = Button(label='🏹 Пойти на охоту', style=discord.ButtonStyle.green, custom_id=self.gen_id())
        hunt_btn.callback = self.hunt_button
        self.add_item(hunt_btn)
        back = Button(label='🔙 В меню', style=discord.ButtonStyle.red, custom_id=self.gen_id())
        back.callback = self.back_to_menu
        self.add_item(back)
        await interaction.response.edit_message(embed=embed, view=self)

    async def back_to_menu(self, interaction):
        await interaction.response.edit_message(content='🏠 **ГЛАВНОЕ МЕНЮ**', view=MainMenuView(self.user_id))

# ===============================
# METAL DETECTOR VIEW
# ===============================

class MetalDetectorView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=600)

    @discord.ui.button(label='🔍 Поиск', style=discord.ButtonStyle.green, custom_id='metal_btn')
    async def search_button(self, interaction, button):
        try:
            user_id = self.user_id
            
            if not has_item(user_id, 'Металлоискатель'):
                embed = discord.Embed(
                    title='❌ НЕТ МЕТАЛЛОИСКАТЕЛЯ',
                    description='Скрафти его в крафтинге! 🔍\n\n📋 Рецепт:\n• 3x Компонент металлоискателя\n• Шанс: 50%\n\n💡 Компоненты: 2x Железо + 20x Компонент электроники',
                    color=discord.Color.red()
                )
                await interaction.response.edit_message(embed=embed, view=self)
                return
            
            cursor.execute('SELECT last_mine FROM mine_cooldowns WHERE user_id = ?', (user_id,))
            res = cursor.fetchone()
            now = int(time.time())
            
            if res and now - res[0] < 120:
                rem = 120 - (now - res[0])
                await interaction.response.edit_message(content=f'⏳ Подожди **{rem} сек**', view=self)
                return
            
            found_item = get_scrap_from_field()
            add_item_to_inventory(user_id, found_item['name'], 1)
            
            cursor.execute('UPDATE mine_cooldowns SET last_mine = ? WHERE user_id = ?', (now, user_id))
            conn.commit()
            
            embed = discord.Embed(title='🔍 РЕЗУЛЬТАТ ПОИСКА', description=f'Ты нашёл **{found_item["name"]}**!', color=discord.Color.gold())
            embed.add_field(name='📝 Описание', value=found_item['desc'], inline=False)
            embed.add_field(name='💰 Цена', value=f'{found_item["value"]} монет', inline=True)
            embed.set_footer(text='⏳ Следующий поиск через 2 минуты')
            
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Ошибка: {e}")

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id='metal_back')
    async def back_button(self, interaction, button):
        embed = discord.Embed(
            title='🔍 МЕТАЛЛОИСКАТЕЛЬ',
            description='Ищи сокровища! 🏗️\n\n⏳ Кулдаун: 2 минуты\n🔍 Нужен металлоискатель (скрафтить)\n💰 Прибыльнее рыбалки и шахты!',
            color=discord.Color.gold()
        )
        await interaction.response.edit_message(embed=embed, view=MetalDetectorView(self.user_id))

# ===============================
# SHOP VIEW
# ===============================

class ShopView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=600)

    @discord.ui.button(label='🛒 Магазин', style=discord.ButtonStyle.blurple, custom_id='shop_btn')
    async def shop_button(self, interaction, button):
        await self.show_shop(interaction)

    async def show_shop(self, interaction):
        embed = discord.Embed(title='🛒 МАГАЗИН', description='Выбери категорию:', color=discord.Color.blue())
        
        select = Select(
            placeholder='📂 Выбери категорию',
            min_values=1,
            max_values=1,
            options=[
                discord.SelectOption(label='🎣 Удочки', value='rods', emoji='🎣'),
                discord.SelectOption(label='⛏️ Кирки', value='pickaxes', emoji='⛏️'),
                discord.SelectOption(label='🔫 Оружие', value='weapons', emoji='🔫'),
                discord.SelectOption(label='🎨 Камуфляжи', value='camouflage', emoji='🎨'),
                discord.SelectOption(label='🔧 Наборы для чистки', value='cleaning', emoji='🔧'),
            ]
        )
        
        async def select_callback(interaction):
            category = interaction.data['values'][0]
            await self.show_category(interaction, category)
        
        select.callback = select_callback
        
        self.clear_items()
        self.add_item(select)
        back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id=self.gen_id())
        back.callback = self.back_callback
        self.add_item(back)
        
        await interaction.response.edit_message(embed=embed, view=self)

    async def show_category(self, interaction, category):
        embed = discord.Embed(color=discord.Color.blue())
        self.clear_items()
        
        if category == 'rods':
            embed.title = '🎣 УДОЧКИ'
            desc = ""
            for name, data in ROD_RARITIES.items():
                dur = data['durability']
                desc += f'• **{name}** — {data["price"]} монет\n'
                desc += f'  📝 {data["desc"]}\n'
                desc += f'  🔧 Прочность: {"∞" if dur == -1 else dur}\n\n'
            embed.description = desc
            for name, data in ROD_RARITIES.items():
                btn = Button(label=f'{name} ({data["price"]}₽)', style=discord.ButtonStyle.secondary, custom_id=self.gen_id())
                btn.callback = self.buy_item
                setattr(btn, 'item_name', name)
                setattr(btn, 'item_price', data['price'])
                self.add_item(btn)
                
        elif category == 'pickaxes':
            embed.title = '⛏️ КИРКИ'
            desc = ""
            for name, data in PICKAXE_RARITIES.items():
                dur = data['durability']
                desc += f'• **{name}** — {data["price"]} монет\n'
                desc += f'  📝 {data["desc"]}\n'
                desc += f'  🔧 Прочность: {"∞" if dur == -1 else dur}\n\n'
            embed.description = desc
            for name, data in PICKAXE_RARITIES.items():
                btn = Button(label=f'{name} ({data["price"]}₽)', style=discord.ButtonStyle.secondary, custom_id=self.gen_id())
                btn.callback = self.buy_item
                setattr(btn, 'item_name', name)
                setattr(btn, 'item_price', data['price'])
                self.add_item(btn)
                
        elif category == 'weapons':
            embed.title = '🔫 ОРУЖИЕ'
            desc = ""
            for name, data in HUNTING_WEAPONS.items():
                desc += f'• **{name}** — {data["price"]} монет\n'
                desc += f'  📊 Класс: {data["class"]}\n'
                desc += f'  📝 {data["desc"]}\n'
                desc += f'  🎯 Цель: {", ".join(data["target"])}\n\n'
            embed.description = desc
            for name, data in HUNTING_WEAPONS.items():
                btn = Button(label=f'{data["emoji"]} {name} ({data["price"]}₽)', style=discord.ButtonStyle.secondary, custom_id=self.gen_id())
                btn.callback = self.buy_weapon
                setattr(btn, 'item_name', name)
                setattr(btn, 'item_price', data['price'])
                self.add_item(btn)
                
        elif category == 'camouflage':
            embed.title = '🎨 КАМУФЛЯЖИ'
            desc = ""
            for key, data in CAMOUFLAGE_TYPES.items():
                if key != 'none':
                    desc += f'• {data["emoji"]} {data["name"]} — {data["price"]} монет\n'
                    desc += f'  📝 {data["desc"]}\n'
                    desc += f'  📊 Бонус: +{data["bonus"]}%\n\n'
            embed.description = desc
            for key, data in CAMOUFLAGE_TYPES.items():
                if key != 'none':
                    btn = Button(label=f'{data["emoji"]} {key.capitalize()} ({data["price"]}₽)', style=discord.ButtonStyle.secondary, custom_id=self.gen_id())
                    btn.callback = self.buy_camo
                    setattr(btn, 'item_key', key)
                    setattr(btn, 'item_price', data['price'])
                    self.add_item(btn)
                    
        elif category == 'cleaning':
            embed.title = '🔧 НАБОРЫ ДЛЯ ЧИСТКИ'
            desc = ""
            for key, data in CLEANING_KITS.items():
                desc += f'• {data["emoji"]} {data["name"]} — {data["price"]} монет\n'
                desc += f'  📝 {data["desc"]}\n'
                desc += f'  📊 Восстанавливает: {data["repair"]}%\n\n'
            embed.description = desc
            for key, data in CLEANING_KITS.items():
                btn = Button(label=f'{data["emoji"]} {key.capitalize()} ({data["price"]}₽)', style=discord.ButtonStyle.secondary, custom_id=self.gen_id())
                btn.callback = self.buy_clean
                setattr(btn, 'item_key', key)
                setattr(btn, 'item_price', data['price'])
                self.add_item(btn)
        
        back = Button(label='🔙 Назад в магазин', style=discord.ButtonStyle.red, custom_id=self.gen_id())
        back.callback = self.back_to_shop
        self.add_item(back)
        
        await interaction.response.edit_message(embed=embed, view=self)

    async def buy_item(self, interaction):
        name = None
        price = None
        for child in self.children:
            if hasattr(child, 'item_name'):
                name = child.item_name
                price = child.item_price
                break
        
        if not name:
            await interaction.response.send_message('❌ Ошибка!', ephemeral=True)
            return
        
        bal = get_balance(self.user_id)
        if bal < price:
            embed = discord.Embed(title='❌ Ошибка', description=f'Нужно {price} монет, у тебя {bal}', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        
        set_balance(self.user_id, bal - price)
        dur = None
        if name in ROD_RARITIES:
            dur = ROD_RARITIES[name]['durability']
        elif name in PICKAXE_RARITIES:
            dur = PICKAXE_RARITIES[name]['durability']
        add_item_to_inventory(self.user_id, name, 1, dur if dur and dur != -1 else -1)
        
        embed = discord.Embed(title='✅ Куплено!', description=f'Ты купил **{name}** за {price} монет!', color=discord.Color.green())
        await interaction.response.edit_message(embed=embed, view=self)

    async def buy_weapon(self, interaction):
        name = None
        price = None
        for child in self.children:
            if hasattr(child, 'item_name'):
                name = child.item_name
                price = child.item_price
                break
        
        if not name:
            await interaction.response.send_message('❌ Ошибка!', ephemeral=True)
            return
        
        bal = get_balance(self.user_id)
        if bal < price:
            embed = discord.Embed(title='❌ Ошибка', description=f'Нужно {price} монет, у тебя {bal}', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        
        cursor.execute('SELECT quality FROM hunting_weapons WHERE user_id = ? AND weapon_name = ?', (self.user_id, name))
        if cursor.fetchone():
            embed = discord.Embed(title='⚠️ Уже есть', description=f'У тебя уже есть {name}!', color=discord.Color.orange())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        
        set_balance(self.user_id, bal - price)
        update_weapon_quality(self.user_id, name, 'normal', 100)
        embed = discord.Embed(title='✅ Куплено!', description=f'Ты купил **{name}** за {price} монет!', color=discord.Color.green())
        await interaction.response.edit_message(embed=embed, view=self)

    async def buy_camo(self, interaction):
        key = None
        price = None
        for child in self.children:
            if hasattr(child, 'item_key'):
                key = child.item_key
                price = child.item_price
                break
        
        if not key:
            await interaction.response.send_message('❌ Ошибка!', ephemeral=True)
            return
        
        bal = get_balance(self.user_id)
        if bal < price:
            embed = discord.Embed(title='❌ Ошибка', description=f'Нужно {price} монет, у тебя {bal}', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        
        set_balance(self.user_id, bal - price)
        update_camouflage(self.user_id, key)
        embed = discord.Embed(title='✅ Куплено!', description=f'Ты купил **{CAMOUFLAGE_TYPES[key]["name"]}** за {price} монет!', color=discord.Color.green())
        await interaction.response.edit_message(embed=embed, view=self)

    async def buy_clean(self, interaction):
        key = None
        price = None
        for child in self.children:
            if hasattr(child, 'item_key'):
                key = child.item_key
                price = child.item_price
                break
        
        if not key:
            await interaction.response.send_message('❌ Ошибка!', ephemeral=True)
            return
        
        bal = get_balance(self.user_id)
        if bal < price:
            embed = discord.Embed(title='❌ Ошибка', description=f'Нужно {price} монет, у тебя {bal}', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        
        cursor.execute('SELECT weapon_name, quality, durability FROM hunting_weapons WHERE user_id = ?', (self.user_id,))
        weapons = cursor.fetchall()
        if not weapons:
            embed = discord.Embed(title='❌ Ошибка', description='Нет оружия для чистки!', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        
        set_balance(self.user_id, bal - price)
        repair = CLEANING_KITS[key]['repair']
        improved = []
        
        for wname, quality, dur in weapons:
            new_dur = min(100, dur + repair)
            if quality == 'poor' and random.randint(1, 100) <= 30:
                quality = 'normal'
                improved.append(f'{wname} → Нормальное')
            elif quality == 'normal' and random.randint(1, 100) <= 10:
                quality = 'factory'
                improved.append(f'{wname} → С завода')
            update_weapon_quality(self.user_id, wname, quality, new_dur)
        
        embed = discord.Embed(title='✅ Очищено!', description=f'Восстановлено на {repair}%', color=discord.Color.green())
        if improved:
            embed.add_field(name='✨ Улучшения', value='\n'.join(improved), inline=False)
        await interaction.response.edit_message(embed=embed, view=self)

    async def back_to_shop(self, interaction):
        await self.show_shop(interaction)

    async def back_callback(self, interaction):
        embed = discord.Embed(
            title='🛒 МАГАЗИН',
            description='Покупай нужные предметы! 📦\n\n🎣 Удочки\n⛏️ Кирки\n🔫 Оружие\n🎨 Камуфляжи\n🔧 Наборы для чистки',
            color=discord.Color.blue()
        )
        await interaction.response.edit_message(embed=embed, view=MainMenuView(self.user_id))

# ===============================
# INVENTORY VIEW
# ===============================

class InventoryView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=600)
        self.update_view()

    def update_view(self):
        self.clear_items()
        inv = get_inventory(self.user_id)
        
        embed = discord.Embed(title='🎒 ИНВЕНТАРЬ', color=discord.Color.blue())
        if not inv:
            embed.description = '📭 Пустой инвентарь.'
        else:
            desc = ""
            for name, qty, dur in inv:
                desc += f'• **{name}** — {qty} шт.'
                if dur != -1:
                    desc += f' (🔧 {dur})'
                desc += '\n'
            embed.description = desc
            embed.set_footer(text='Выбери предмет')
            
            options = []
            for name, qty, dur in inv:
                label = f'{name} ({qty} шт.)'
                if dur != -1:
                    label += f' 🔧{dur}'
                options.append(discord.SelectOption(label=label[:100], value=name, description=f'Кол-во: {qty}', emoji='📦'))
            
            if options:
                select = Select(placeholder='📂 Выбери предмет', min_values=1, max_values=1, options=options[:25])
                select.callback = self.select_callback
                self.add_item(select)
        
        back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id=self.gen_id())
        back.callback = self.back_callback
        self.add_item(back)
        self.message = embed

    async def select_callback(self, interaction):
        name = interaction.data['values'][0]
        cursor.execute('SELECT quantity, durability FROM inventory WHERE user_id = ? AND item_name = ?', (self.user_id, name))
        res = cursor.fetchone()
        if not res:
            return
        qty, dur = res
        
        embed = discord.Embed(title=f'🎒 {name}', color=discord.Color.blue())
        embed.add_field(name='📦 Количество', value=f'{qty} шт.', inline=True)
        if dur != -1:
            embed.add_field(name='🔧 Прочность', value=f'{dur} использований', inline=True)
        
        price = None
        for fish in FISH:
            if fish['name'] == name:
                price = fish['value']
                break
        if not price:
            for ore in ORES:
                if ore['name'] == name:
                    price = ore['value']
                    break
        if not price:
            for item in SCRAP_ITEMS:
                if item['name'] == name:
                    price = item['value']
                    break
        if not price:
            for item in ELECTRONICS_ITEMS:
                if item['name'] == name:
                    price = item['value']
                    break
        if not price:
            for item in RARE_COINS:
                if item['name'] == name:
                    price = item['value']
                    break
        if not price:
            cursor.execute('SELECT price FROM shop WHERE item_name = ?', (name,))
            shop_res = cursor.fetchone()
            if shop_res:
                price = shop_res[0] // 2
        
        if price:
            embed.add_field(name='💰 Цена продажи', value=f'{price} монет', inline=True)
        
        self.clear_items()
        
        if price:
            sell_btn = Button(label='💰 Продать', style=discord.ButtonStyle.green, custom_id=self.gen_id())
            sell_btn.callback = self.sell_item
            setattr(sell_btn, 'item_name', name)
            self.add_item(sell_btn)
        
        delete_btn = Button(label='🗑️ Удалить', style=discord.ButtonStyle.red, custom_id=self.gen_id())
        delete_btn.callback = self.delete_item
        setattr(delete_btn, 'item_name', name)
        self.add_item(delete_btn)
        
        back = Button(label='🔙 Назад', style=discord.ButtonStyle.gray, custom_id=self.gen_id())
        back.callback = self.back_callback
        self.add_item(back)
        
        await interaction.response.edit_message(embed=embed, view=self)

    async def sell_item(self, interaction):
        name = None
        for child in self.children:
            if hasattr(child, 'item_name'):
                name = child.item_name
                break
        
        if not name:
            await interaction.response.send_message('❌ Ошибка!', ephemeral=True)
            return
        
        price = None
        for fish in FISH:
            if fish['name'] == name:
                price = fish['value']
                break
        if not price:
            for ore in ORES:
                if ore['name'] == name:
                    price = ore['value']
                    break
        if not price:
            for item in SCRAP_ITEMS:
                if item['name'] == name:
                    price = item['value']
                    break
        if not price:
            for item in ELECTRONICS_ITEMS:
                if item['name'] == name:
                    price = item['value']
                    break
        if not price:
            for item in RARE_COINS:
                if item['name'] == name:
                    price = item['value']
                    break
        
        if not price:
            embed = discord.Embed(title='❌ Ошибка', description='Этот предмет нельзя продать!', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        
        if not remove_item_from_inventory(self.user_id, name, 1):
            embed = discord.Embed(title='❌ Ошибка', description='Нет этого предмета!', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        
        set_balance(self.user_id, get_balance(self.user_id) + price)
        embed = discord.Embed(title='💰 Продано!', description=f'Продано **{name}** за {price} монет!', color=discord.Color.gold())
        await interaction.response.edit_message(embed=embed, view=self)
        self.update_view()

    async def delete_item(self, interaction):
        name = None
        for child in self.children:
            if hasattr(child, 'item_name'):
                name = child.item_name
                break
        
        if not name:
            await interaction.response.send_message('❌ Ошибка!', ephemeral=True)
            return
        
        if remove_item_from_inventory(self.user_id, name, 1):
            embed = discord.Embed(title='🗑️ Удалено!', description=f'{name} удалён.', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
        else:
            embed = discord.Embed(title='❌ Ошибка', description='Не удалось удалить.', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
        self.update_view()

    async def back_callback(self, interaction):
        embed = discord.Embed(
            title='🎒 ИНВЕНТАРЬ',
            description='Все твои предметы! 📦\n\n📋 Выбери предмет для просмотра',
            color=discord.Color.blue()
        )
        self.update_view()
        await interaction.response.edit_message(embed=embed, view=self)

# ===============================
# CRAFTING VIEW
# ===============================

class CraftingView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=600)

    @discord.ui.button(label='🔨 Крафтить', style=discord.ButtonStyle.blurple, custom_id='craft_btn')
    async def craft_button(self, interaction, button):
        await self.show_craft(interaction)

    async def show_craft(self, interaction):
        embed = discord.Embed(title='🔨 КРАФТИНГ', description='Выбери рецепт:', color=discord.Color.orange())
        
        options = []
        # Основные рецепты
        for recipe_name, recipe in CRAFT_RECIPES.items():
            desc = f"📋 {', '.join([f'{k} x{v}' for k,v in recipe['ingredients'].items()])}"
            if 'price' in recipe:
                desc += f" | 💰 {recipe['price']} монет"
            if 'chance' in recipe:
                desc += f" | ⚡ {recipe['chance']}%"
            options.append(discord.SelectOption(label=recipe_name[:100], value=f"main_{recipe_name}", description=desc[:100], emoji='🔨'))
        
        # Бонусные рецепты
        for recipe_name, recipe in BONUS_RECIPES.items():
            desc = f"📋 {', '.join([f'{k} x{v}' for k,v in recipe['ingredients'].items()])}"
            desc += f" | ✨ +{recipe['bonus_value']} {recipe['bonus_type']}"
            options.append(discord.SelectOption(label=recipe_name[:100], value=f"bonus_{recipe_name}", description=desc[:100], emoji='🛠️'))
        
        # Рецепты Mindustry
        for recipe_name, recipe in MINDUSTRY_RECIPES.items():
            desc = f"📋 {', '.join([f'{k} x{v}' for k,v in recipe['ingredients'].items()])}"
            if 'chance' in recipe:
                desc += f" | ⚡ {recipe['chance']}%"
            options.append(discord.SelectOption(label=recipe_name[:100], value=f"mind_{recipe_name}", description=desc[:100], emoji='⚙️'))
        
        select = Select(placeholder='🔨 Выбери рецепт', min_values=1, max_values=1, options=options[:25])
        
        async def select_callback(interaction):
            value = interaction.data['values'][0]
            if value.startswith('main_'):
                recipe_name = value.replace('main_', '')
                await self.do_craft(interaction, recipe_name, 'main')
            elif value.startswith('bonus_'):
                recipe_name = value.replace('bonus_', '')
                await self.do_bonus_craft(interaction, recipe_name)
            elif value.startswith('mind_'):
                recipe_name = value.replace('mind_', '')
                await self.do_mindustry_craft(interaction, recipe_name)
        
        select.callback = select_callback
        
        self.clear_items()
        self.add_item(select)
        back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id=self.gen_id())
        back.callback = self.back_callback
        self.add_item(back)
        
        await interaction.response.edit_message(embed=embed, view=self)

    async def do_craft(self, interaction, recipe_name, recipe_type):
        recipe = CRAFT_RECIPES.get(recipe_name)
        if not recipe:
            embed = discord.Embed(title='❌ Ошибка', description='Рецепт не найден!', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        
        success, msg = check_craft(self.user_id, recipe_name)
        if not success:
            embed = discord.Embed(title='❌ Ошибка', description=msg, color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        
        embed = discord.Embed(
            title='🔨 ПОДТВЕРЖДЕНИЕ',
            description=f'Скрафтить **{recipe_name}**?\n\n📋 Ингредиенты:\n' + '\n'.join([f'• {k} x{v}' for k,v in recipe['ingredients'].items()]) + (f'\n💰 Цена: {recipe["price"]} монет' if 'price' in recipe else '') + (f'\n⚡ Шанс: {recipe["chance"]}%' if 'chance' in recipe else ''),
            color=discord.Color.orange()
        )
        
        self.clear_items()
        confirm = Button(label='✅ Крафтить', style=discord.ButtonStyle.green, custom_id=self.gen_id())
        confirm.callback = self.confirm_craft
        setattr(confirm, 'recipe_name', recipe_name)
        setattr(confirm, 'recipe_type', recipe_type)
        self.add_item(confirm)
        cancel = Button(label='❌ Отмена', style=discord.ButtonStyle.red, custom_id=self.gen_id())
        cancel.callback = self.back_callback
        self.add_item(cancel)
        
        await interaction.response.edit_message(embed=embed, view=self)

    async def confirm_craft(self, interaction):
        recipe_name = None
        recipe_type = None
        for child in self.children:
            if hasattr(child, 'recipe_name'):
                recipe_name = child.recipe_name
                recipe_type = child.recipe_type
                break
        
        if not recipe_name:
            await interaction.response.send_message('❌ Ошибка!', ephemeral=True)
            return
        
        success, msg = do_craft(self.user_id, recipe_name)
        embed = discord.Embed(title='🔨 РЕЗУЛЬТАТ', description=msg, color=discord.Color.green() if success else discord.Color.red())
        await interaction.response.edit_message(embed=embed, view=self)
        await self.show_craft(interaction)

    async def do_bonus_craft(self, interaction, recipe_name):
        recipe = BONUS_RECIPES.get(recipe_name)
        if not recipe:
            embed = discord.Embed(title='❌ Ошибка', description='Рецепт не найден!', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        
        # Проверяем ингредиенты
        for item, qty in recipe['ingredients'].items():
            if get_item_quantity(self.user_id, item) < qty:
                embed = discord.Embed(title='❌ Ошибка', description=f'Не хватает {item}! Нужно: {qty}', color=discord.Color.red())
                await interaction.response.edit_message(embed=embed, view=self)
                return
        
        # Забираем ингредиенты
        for item, qty in recipe['ingredients'].items():
            remove_item_from_inventory(self.user_id, item, qty)
        
        add_item_to_inventory(self.user_id, recipe_name, recipe['quantity'])
        
        embed = discord.Embed(
            title='✅ УСПЕШНО!',
            description=f'Ты создал **{recipe_name}**!\n\n✨ Бонус: +{recipe["bonus_value"]} к {recipe["bonus_type"]}\n📝 {recipe["desc"]}',
            color=discord.Color.green()
        )
        await interaction.response.edit_message(embed=embed, view=self)
        await self.show_craft(interaction)

    async def do_mindustry_craft(self, interaction, recipe_name):
        recipe = MINDUSTRY_RECIPES.get(recipe_name)
        if not recipe:
            embed = discord.Embed(title='❌ Ошибка', description='Рецепт не найден!', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        
        for item, qty in recipe['ingredients'].items():
            if get_item_quantity(self.user_id, item) < qty:
                embed = discord.Embed(title='❌ Ошибка', description=f'Не хватает {item}! Нужно: {qty}', color=discord.Color.red())
                await interaction.response.edit_message(embed=embed, view=self)
                return
        
        if 'chance' in recipe:
            if random.randint(1, 100) > recipe['chance']:
                for item, qty in recipe['ingredients'].items():
                    remove_item_from_inventory(self.user_id, item, qty)
                embed = discord.Embed(title='❌ ПРОВАЛ', description=f'Крафт провалился! Ингредиенты сгорели. Шанс был {recipe["chance"]}%', color=discord.Color.red())
                await interaction.response.edit_message(embed=embed, view=self)
                await self.show_craft(interaction)
                return
        
        for item, qty in recipe['ingredients'].items():
            remove_item_from_inventory(self.user_id, item, qty)
        
        add_item_to_inventory(self.user_id, recipe_name, recipe['quantity'])
        
        embed = discord.Embed(
            title='✅ УСПЕШНО!',
            description=f'Ты создал **{recipe_name}** x{recipe["quantity"]}!\n📝 {recipe["desc"]}',
            color=discord.Color.green()
        )
        await interaction.response.edit_message(embed=embed, view=self)
        await self.show_craft(interaction)

    async def back_callback(self, interaction):
        embed = discord.Embed(
            title='🔨 КРАФТИНГ',
            description='Создавай легендарные предметы! 🔧\n\n🔩 Компонент металлоискателя\n🔍 Металлоискатель (50%)\n🎣 Удочка рыбака Анида (50%, 1M)\n🛠️ Бонусные предметы\n⚙️ Рецепты Mindustry',
            color=discord.Color.orange()
        )
        await interaction.response.edit_message(embed=embed, view=MainMenuView(self.user_id))

# ===============================
# AUCTION VIEW
# ===============================

class AuctionView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=600)

    @discord.ui.button(label='📦 Выставить товар', style=discord.ButtonStyle.green, custom_id='auction_list')
    async def list_button(self, interaction, button):
        await interaction.response.send_modal(AuctionListModal(self.user_id))

    @discord.ui.button(label='🛒 Купить товар', style=discord.ButtonStyle.blurple, custom_id='auction_buy')
    async def buy_button(self, interaction, button):
        await self.show_auction(interaction)

    @discord.ui.button(label='🗑️ Снять товар', style=discord.ButtonStyle.red, custom_id='auction_remove')
    async def remove_button(self, interaction, button):
        await self.show_my_items(interaction)

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id='auction_back')
    async def back_button(self, interaction, button):
        embed = discord.Embed(
            title='🏪 АУКЦИОН',
            description='Продавай и покупай предметы! 💰\n\n📦 Выставить товар\n🛒 Купить товар\n🗑️ Снять свой товар',
            color=discord.Color.purple()
        )
        await interaction.response.edit_message(embed=embed, view=MainMenuView(self.user_id))

    async def show_auction(self, interaction):
        items = get_auction_items()
        
        embed = discord.Embed(title='🛒 АУКЦИОН', description='Доступные товары:', color=discord.Color.purple())
        
        if not items:
            embed.description = '📭 Товаров нет!'
        else:
            desc = ""
            for item_id, seller_id, item_name, quantity, price in items:
                try:
                    seller = await bot.fetch_user(seller_id)
                    seller_name = seller.name
                except:
                    seller_name = f'ID:{seller_id}'
                desc += f'• #{item_id} **{item_name}** x{quantity} — {price} монет\n'
                desc += f'  👤 {seller_name}\n\n'
            embed.description = desc
            embed.set_footer(text='Нажми на кнопку товара для покупки')
        
        self.clear_items()
        for item_id, seller_id, item_name, quantity, price in items:
            if seller_id != self.user_id:
                btn = Button(label=f'#{item_id} {item_name}', style=discord.ButtonStyle.secondary, custom_id=f'buy_{item_id}')
                btn.callback = self.buy_item
                setattr(btn, 'item_id', item_id)
                self.add_item(btn)
        
        back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id=self.gen_id())
        back.callback = self.back_callback
        self.add_item(back)
        
        await interaction.response.edit_message(embed=embed, view=self)

    async def show_my_items(self, interaction):
        items = get_auction_items()
        my_items = [i for i in items if i[1] == self.user_id]
        
        embed = discord.Embed(title='🗑️ МОИ ТОВАРЫ', description='Твои товары на аукционе:', color=discord.Color.blue())
        
        if not my_items:
            embed.description = '📭 У тебя нет товаров на аукционе!'
        else:
            desc = ""
            for item_id, seller_id, item_name, quantity, price in my_items:
                desc += f'• #{item_id} **{item_name}** x{quantity} — {price} монет\n'
            embed.description = desc
            embed.set_footer(text='Нажми на кнопку товара для снятия')
        
        self.clear_items()
        for item_id, seller_id, item_name, quantity, price in my_items:
            btn = Button(label=f'#{item_id} {item_name}', style=discord.ButtonStyle.red, custom_id=f'remove_{item_id}')
            btn.callback = self.remove_item
            setattr(btn, 'item_id', item_id)
            self.add_item(btn)
        
        back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id=self.gen_id())
        back.callback = self.back_callback
        self.add_item(back)
        
        await interaction.response.edit_message(embed=embed, view=self)

    async def buy_item(self, interaction):
        item_id = None
        for child in self.children:
            if hasattr(child, 'item_id'):
                item_id = child.item_id
                break
        
        if not item_id:
            await interaction.response.send_message('❌ Ошибка!', ephemeral=True)
            return
        
        success, msg = buy_auction_item(self.user_id, item_id)
        embed = discord.Embed(title='🛒 ПОКУПКА', description=msg, color=discord.Color.green() if success else discord.Color.red())
        await interaction.response.edit_message(embed=embed, view=self)
        await self.show_auction(interaction)

    async def remove_item(self, interaction):
        item_id = None
        for child in self.children:
            if hasattr(child, 'item_id'):
                item_id = child.item_id
                break
        
        if not item_id:
            await interaction.response.send_message('❌ Ошибка!', ephemeral=True)
            return
        
        success, msg = remove_auction_item(self.user_id, item_id)
        embed = discord.Embed(title='🗑️ СНЯТИЕ', description=msg, color=discord.Color.green() if success else discord.Color.red())
        await interaction.response.edit_message(embed=embed, view=self)
        await self.show_my_items(interaction)

    async def back_callback(self, interaction):
        embed = discord.Embed(
            title='🏪 АУКЦИОН',
            description='Продавай и покупай предметы! 💰\n\n📦 Выставить товар\n🛒 Купить товар\n🗑️ Снять свой товар',
            color=discord.Color.purple()
        )
        await interaction.response.edit_message(embed=embed, view=AuctionView(self.user_id))

class AuctionListModal(Modal, title='📦 Выставить товар'):
    def __init__(self, user_id):
        super().__init__()
        self.user_id = user_id

    item_name = TextInput(label='Название предмета', placeholder='Золотая монета', required=True)
    quantity = TextInput(label='Количество', placeholder='1', required=True, max_length=10)
    price = TextInput(label='Цена', placeholder='100', required=True, max_length=10)

    async def on_submit(self, interaction):
        try:
            name = self.item_name.value
            qty = int(self.quantity.value)
            price = int(self.price.value)
            
            if qty <= 0 or price <= 0:
                await interaction.response.send_message('❌ Количество и цена должны быть больше 0!', ephemeral=True)
                return
            
            success, msg = list_auction_item(self.user_id, name, qty, price)
            embed = discord.Embed(title='📦 АУКЦИОН', description=msg, color=discord.Color.green() if success else discord.Color.red())
            await interaction.response.send_message(embed=embed, ephemeral=True)
        except ValueError:
            await interaction.response.send_message('❌ Введи числа!', ephemeral=True)

# ===============================
# TRANSFER VIEW
# ===============================

class TransferView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=600)

    @discord.ui.button(label='💸 Передать', style=discord.ButtonStyle.green, custom_id='transfer_btn')
    async def transfer_button(self, interaction, button):
        embed = discord.Embed(
            title='💸 ПЕРЕДАТЬ МОНЕТЫ',
            description='Команда: `!передать @пользователь сумма`\n\n📌 Пример: `!передать @Имя 100`',
            color=discord.Color.blue()
        )
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id='transfer_back')
    async def back_button(self, interaction, button):
        embed = discord.Embed(
            title='💸 ПЕРЕДАТЬ МОНЕТЫ',
            description='Делись богатством! 💎\n\nКоманда: `!передать @пользователь сумма`\nПример: `!передать @Имя 100`',
            color=discord.Color.blue()
        )
        await interaction.response.edit_message(embed=embed, view=TransferView(self.user_id))

# ===============================
# TOP VIEW
# ===============================

class TopView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=600)
        self.current_page = 0
        self.pages = [
            ("💰 Богатство", "SELECT user_id, balance FROM users ORDER BY balance DESC LIMIT 10", "монет"),
            ("🎣 Рыбалка", "SELECT user_id, total_caught, best_fish FROM fishing_cooldowns ORDER BY total_caught DESC LIMIT 10", "рыб"),
            ("⛏️ Шахта", "SELECT user_id, total_mined, best_ore FROM mine_cooldowns ORDER BY total_mined DESC LIMIT 10", "руд"),
            ("🏹 Охота", "SELECT user_id, total_hunts, best_trophy FROM hunting_cooldowns ORDER BY total_hunts DESC LIMIT 10", "охот"),
            ("🎰 Казино", "SELECT user_id, total_won, biggest_win FROM casino_stats ORDER BY total_won DESC LIMIT 10", "выиграно")
        ]

    async def show_page(self, interaction, page_num):
        if page_num < 0 or page_num >= len(self.pages):
            return
        
        title, query, unit = self.pages[page_num]
        cursor.execute(query)
        data = cursor.fetchall()
        
        embed = discord.Embed(
            title=f"🏆 {title}",
            description="🏅 **ТОП-3**\n" + "═" * 30 + "\n",
            color=discord.Color.gold()
        )
        
        if not data:
            embed.description = "📭 Нет данных!"
        else:
            desc = ""
            # ТОП-3 с медалями
            medals = ["🥇", "🥈", "🥉"]
            for i, row in enumerate(data[:3], 1):
                try:
                    user = await bot.fetch_user(row[0])
                    name_display = user.name
                except:
                    name_display = f"ID: {row[0]}"
                
                if len(row) >= 3:
                    medal = medals[i-1] if i <= 3 else f"#{i}"
                    desc += f"{medal} **{name_display}** — {row[1]} {unit}"
                    if row[2]:
                        desc += f" (🏆 {row[2]})"
                    desc += "\n"
                else:
                    medal = medals[i-1] if i <= 3 else f"#{i}"
                    desc += f"{medal} **{name_display}** — {row[1]} {unit}\n"
            
            # Остальные (4-10)
            if len(data) > 3:
                desc += "\n📊 **Остальные**\n" + "─" * 20 + "\n"
                for i, row in enumerate(data[3:], 4):
                    try:
                        user = await bot.fetch_user(row[0])
                        name_display = user.name
                    except:
                        name_display = f"ID: {row[0]}"
                    
                    if len(row) >= 3:
                        desc += f"#{i} **{name_display}** — {row[1]} {unit}"
                        if row[2]:
                            desc += f" ({row[2]})"
                        desc += "\n"
                    else:
                        desc += f"#{i} **{name_display}** — {row[1]} {unit}\n"
            
            embed.description = desc
        
        embed.set_footer(text=f"📌 Страница {page_num + 1}/{len(self.pages)}")
        
        self.clear_items()
        
        # Только кнопки навигации и назад
        if page_num > 0:
            prev = Button(label='◀️', style=discord.ButtonStyle.secondary, custom_id=self.gen_id())
            prev.callback = self.prev_page
            self.add_item(prev)
        
        if page_num < len(self.pages) - 1:
            next_btn = Button(label='▶️', style=discord.ButtonStyle.secondary, custom_id=self.gen_id())
            next_btn.callback = self.next_page
            self.add_item(next_btn)
        
        back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id=self.gen_id())
        back.callback = self.back_callback
        self.add_item(back)
        
        await interaction.response.edit_message(embed=embed, view=self)

    async def prev_page(self, interaction):
        self.current_page -= 1
        await self.show_page(interaction, self.current_page)

    async def next_page(self, interaction):
        self.current_page += 1
        await self.show_page(interaction, self.current_page)

    async def back_callback(self, interaction):
        embed = discord.Embed(
            title='🏆 ТОПЫ',
            description='Кто самый крутой? 📊\n\n💰 Богатство\n🎣 Рыбалка\n⛏️ Шахта\n🏹 Охота\n🎰 Казино',
            color=discord.Color.gold()
        )
        await interaction.response.edit_message(embed=embed, view=MainMenuView(self.user_id))

    @discord.ui.button(label='🏆 Топы', style=discord.ButtonStyle.blurple)
    async def show_top(self, interaction, button):
        await self.show_page(interaction, 0)

# ===============================
# MARRIAGE VIEW
# ===============================

class MarriageMainView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=600)

    @discord.ui.button(label='💍 Состояние', style=discord.ButtonStyle.green, custom_id='marriage_status')
    async def status_button(self, interaction, button):
        try:
            if not is_married(self.user_id):
                embed = discord.Embed(title='💔 Не в браке', description='Найди любовь! 💕', color=discord.Color.red())
                await interaction.response.edit_message(embed=embed, view=self)
                return
            
            partner = get_partner(self.user_id)
            love = get_love_points(self.user_id)
            duration = get_marriage_duration(self.user_id)
            days = duration // 86400
            
            try:
                pu = await bot.fetch_user(partner)
                pname = pu.name
            except:
                pname = f'ID: {partner}'
            
            ring = get_marriage_ring(self.user_id)
            rd = RING_TYPES[ring['type']]
            
            embed = discord.Embed(title='💍 БРАК', color=discord.Color.gold())
            embed.add_field(name='💕 Супруг', value=pname, inline=True)
            embed.add_field(name='💍 Кольцо', value=f'{rd["name"]} (+{ring["bonus"]})', inline=True)
            embed.add_field(name='❤️ Любовь', value=love, inline=True)
            embed.add_field(name='⏳ Вместе', value=f'{days} дней', inline=True)
            
            await interaction.response.edit_message(embed=embed, view=self)
        except:
            pass

    @discord.ui.button(label='💕 Предложить', style=discord.ButtonStyle.blurple, custom_id='marriage_propose')
    async def propose_button(self, interaction, button):
        embed = discord.Embed(
            title='💕 ПРЕДЛОЖЕНИЕ',
            description='Команда: `!предложить @пользователь`\n\nТребования: 5000 монет',
            color=discord.Color.pink()
        )
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label='💍 Кольца', style=discord.ButtonStyle.blurple, custom_id='marriage_rings')
    async def ring_shop_button(self, interaction, button):
        await interaction.response.edit_message(content='💍 **КОЛЬЦА**', view=RingShopView(self.user_id))

    @discord.ui.button(label='🎁 Подарить', style=discord.ButtonStyle.blurple, custom_id='marriage_gift')
    async def gift_button(self, interaction, button):
        embed = discord.Embed(
            title='🎁 ПОДАРОК',
            description='Команда: `!подарить @пользователь тип`\n\n💐 цветы - 100 монет (+5 любви)\n🍫 шоколад - 200 монет (+10 любви)\n🧸 игрушка - 500 монет (+20 любви)\n💍 кольцо - 1000 монет (+30 любви)\n✨ бриллиант - 5000 монет (+100 любви)',
            color=discord.Color.pink()
        )
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label='💔 Развод', style=discord.ButtonStyle.danger, custom_id='marriage_divorce')
    async def divorce_button(self, interaction, button):
        embed = discord.Embed(
            title='💔 РАЗВОД',
            description='Команда: `!развод @пользователь`\n\nСтоимость: 5000 монет',
            color=discord.Color.red()
        )
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id='marriage_back')
    async def back_button(self, interaction, button):
        embed = discord.Embed(
            title='💍 СВАДЕБНАЯ СИСТЕМА',
            description='Найди свою любовь! 💕\n\n💕 Предложить брак\n💍 Купить кольцо\n🎁 Подарить подарок\n💔 Развод',
            color=discord.Color.pink()
        )
        await interaction.response.edit_message(embed=embed, view=MainMenuView(self.user_id))

class RingShopView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=600)

    @discord.ui.button(label='💍 Кольца', style=discord.ButtonStyle.blurple, custom_id='ring_shop')
    async def ring_shop_button(self, interaction, button):
        embed = discord.Embed(title='💍 МАГАЗИН КОЛЕЦ', description='⚠️ Для покупки нужно состоять в браке!', color=discord.Color.gold())
        desc = ""
        for key, data in RING_TYPES.items():
            desc += f'• {data["name"]} — {data["price"]} монет\n'
            desc += f'  📊 Бонус: +{data["bonus"]}\n'
            desc += f'  📝 {data["desc"]}\n\n'
        embed.description = desc
        
        self.clear_items()
        for key, data in RING_TYPES.items():
            btn = Button(label=data['name'], style=discord.ButtonStyle.secondary, custom_id=f'ring_{key}')
            btn.callback = self.buy_ring
            setattr(btn, 'ring_key', key)
            setattr(btn, 'ring_price', data['price'])
            self.add_item(btn)
        
        back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id=self.gen_id())
        back.callback = self.back_callback
        self.add_item(back)
        
        await interaction.response.edit_message(embed=embed, view=self)

    async def buy_ring(self, interaction):
        key = None
        price = None
        for child in self.children:
            if hasattr(child, 'ring_key'):
                key = child.ring_key
                price = child.ring_price
                break
        
        if not key:
            await interaction.response.send_message('❌ Ошибка!', ephemeral=True)
            return
        
        if not is_married(self.user_id):
            embed = discord.Embed(title='❌ Ошибка', description='Сначала вступи в брак!', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        
        bal = get_balance(self.user_id)
        if bal < price:
            embed = discord.Embed(title='❌ Ошибка', description=f'Нужно {price} монет, у тебя {bal}', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        
        set_balance(self.user_id, bal - price)
        update_marriage_ring(self.user_id, key)
        
        partner = get_partner(self.user_id)
        if partner:
            update_marriage_ring(partner, key)
        
        embed = discord.Embed(title='✅ Куплено!', description=f'Ты купил **{RING_TYPES[key]["name"]}** за {price} монет!', color=discord.Color.gold())
        await interaction.response.edit_message(embed=embed, view=self)

    async def back_callback(self, interaction):
        embed = discord.Embed(
            title='💍 СВАДЕБНАЯ СИСТЕМА',
            description='Найди свою любовь! 💕\n\n💕 Предложить брак\n💍 Купить кольцо\n🎁 Подарить подарок\n💔 Развод',
            color=discord.Color.pink()
        )
        await interaction.response.edit_message(embed=embed, view=MainMenuView(self.user_id))

class MarriageProposalView(BaseView):
    def __init__(self, from_user, to_user):
        super().__init__(to_user, timeout=300)
        self.from_user = from_user
        self.to_user = to_user

    @discord.ui.button(label='💕 Принять', style=discord.ButtonStyle.green, custom_id='propose_accept')
    async def accept(self, interaction, button):
        try:
            bal = get_balance(self.from_user)
            if bal < 5000:
                await interaction.response.send_message(f'❌ У <@{self.from_user}> не хватает монет!', ephemeral=True)
                return
            set_balance(self.from_user, bal - 5000)
            cursor.execute('INSERT INTO marriages (user1_id, user2_id, marriage_date, love_points) VALUES (?, ?, ?, ?)',
                           (self.from_user, self.to_user, int(time.time()), 0))
            conn.commit()
            cursor.execute('UPDATE marriage_proposals SET status = "accepted" WHERE from_user = ? AND to_user = ?',
                           (self.from_user, self.to_user))
            conn.commit()
            update_marriage_ring(self.from_user, 'bronze')
            update_marriage_ring(self.to_user, 'bronze')
            embed = discord.Embed(
                title='💕 ПОЗДРАВЛЯЕМ!',
                description=f'{interaction.user.mention} и <@{self.from_user}> теперь муж и жена! 💕',
                color=discord.Color.gold()
            )
            await interaction.response.edit_message(embed=embed, view=None)
        except:
            pass

    @discord.ui.button(label='❌ Отказать', style=discord.ButtonStyle.red, custom_id='propose_decline')
    async def decline(self, interaction, button):
        cursor.execute('UPDATE marriage_proposals SET status = "declined" WHERE from_user = ? AND to_user = ?',
                       (self.from_user, self.to_user))
        conn.commit()
        embed = discord.Embed(title='❌ ОТКАЗ', description='Предложение отклонено.', color=discord.Color.red())
        await interaction.response.edit_message(embed=embed, view=None)

# ===============================
# CASINO VIEW
# ===============================

class CasinoView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=600)

    @discord.ui.button(label='🎰 Казино', style=discord.ButtonStyle.blurple, custom_id='casino_btn')
    async def casino_button(self, interaction, button):
        embed = discord.Embed(title='🎰 КАЗИНО', description='Выбери игру:', color=discord.Color.gold())
        
        games = [
            ('🎰 Слоты', SlotsView),
            ('♠️ Блэкджек', BlackjackView),
            ('🎯 Рулетка', RouletteView),
            ('🎲 Крэпс', CrapsView)
        ]
        
        self.clear_items()
        for name, view_class in games:
            btn = Button(label=name, style=discord.ButtonStyle.secondary, custom_id=f'game_{name}')
            btn.callback = self.game_callback
            setattr(btn, 'game_name', name)
            self.add_item(btn)
        
        back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id=self.gen_id())
        back.callback = self.back_callback
        self.add_item(back)
        
        await interaction.response.edit_message(embed=embed, view=self)

    async def game_callback(self, interaction):
        name = None
        for child in self.children:
            if hasattr(child, 'game_name'):
                name = child.game_name
                break
        
        if not name:
            return
        
        views = {
            '🎰 Слоты': SlotsView,
            '♠️ Блэкджек': BlackjackView,
            '🎯 Рулетка': RouletteView,
            '🎲 Крэпс': CrapsView
        }
        view_class = views.get(name)
        if view_class:
            embed = discord.Embed(title=name, description='Выбери ставку! 🎲', color=discord.Color.gold())
            await interaction.response.edit_message(embed=embed, view=view_class(self.user_id))

    async def back_callback(self, interaction):
        embed = discord.Embed(
            title='🎰 КАЗИНО',
            description='Рискни и выиграй! 🎲\n\n🎰 Слоты — x3-x10\n♠️ Блэкджек — x2\n🎯 Рулетка — x2/x36\n🎲 Крэпс — x2',
            color=discord.Color.gold()
        )
        await interaction.response.edit_message(embed=embed, view=MainMenuView(self.user_id))

# ===============================
# SLOTS VIEW
# ===============================

class SlotsView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=600)
        self.bet = 0
        self.reels = ['🍒', '🍋', '🍊', '🍇', '🔔', '💎', '7️⃣']

    def spin(self):
        return [random.choice(self.reels) for _ in range(3)]

    def check_win(self, reels):
        if reels[0] == reels[1] == reels[2]:
            if reels[0] == '7️⃣': return 10
            elif reels[0] == '💎': return 8
            elif reels[0] == '🔔': return 5
            else: return 3
        elif reels[0] == reels[1] or reels[1] == reels[2] or reels[0] == reels[2]:
            if '7️⃣' in reels or '💎' in reels: return 2
            return 1
        return 0

    @discord.ui.button(label='💰 10', style=discord.ButtonStyle.green, custom_id='slot_10')
    async def bet_10(self, interaction, button):
        if get_balance(self.user_id) < 10:
            await interaction.response.send_message('❌ Мало монет!', ephemeral=True)
            return
        self.bet = 10
        await self.play(interaction)

    @discord.ui.button(label='💰 50', style=discord.ButtonStyle.green, custom_id='slot_50')
    async def bet_50(self, interaction, button):
        if get_balance(self.user_id) < 50:
            await interaction.response.send_message('❌ Мало монет!', ephemeral=True)
            return
        self.bet = 50
        await self.play(interaction)

    @discord.ui.button(label='💰 100', style=discord.ButtonStyle.green, custom_id='slot_100')
    async def bet_100(self, interaction, button):
        if get_balance(self.user_id) < 100:
            await interaction.response.send_message('❌ Мало монет!', ephemeral=True)
            return
        self.bet = 100
        await self.play(interaction)

    async def play(self, interaction):
        try:
            bal = get_balance(self.user_id)
            if bal < self.bet:
                await interaction.response.send_message('❌ Мало монет!', ephemeral=True)
                return
            set_balance(self.user_id, bal - self.bet)
            reels = self.spin()
            mult = self.check_win(reels)
            win = self.bet * mult
            if win > 0:
                set_balance(self.user_id, get_balance(self.user_id) + win)
            embed = discord.Embed(title='🎰 СЛОТЫ', description=' | '.join(reels), color=discord.Color.gold())
            if win > 0:
                embed.add_field(name='🎉 ВЫИГРЫШ!', value=f'+{win} (x{mult})', inline=True)
            else:
                embed.add_field(name='😔 Проигрыш', value=f'-{self.bet}', inline=True)
            embed.add_field(name='💰 Баланс', value=f'{get_balance(self.user_id)} монет', inline=True)
            await interaction.response.edit_message(embed=embed, view=self)
        except:
            pass

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id='slot_back')
    async def back_button(self, interaction, button):
        embed = discord.Embed(
            title='🎰 КАЗИНО',
            description='Рискни и выиграй! 🎲\n\n🎰 Слоты — x3-x10\n♠️ Блэкджек — x2\n🎯 Рулетка — x2/x36\n🎲 Крэпс — x2',
            color=discord.Color.gold()
        )
        await interaction.response.edit_message(embed=embed, view=CasinoView(self.user_id))

# ===============================
# BLACKJACK VIEW
# ===============================

class BlackjackView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=600)
        self.bet = 0
        self.player = []
        self.dealer = []
        self.state = 'betting'

    def get_card(self):
        v = random.randint(1, 10)
        names = {1: 'Туз', 10: 'Король', 9: 'Дама', 8: 'Валет'}
        return {'value': v, 'name': names.get(v, str(v))}

    def hand_value(self, hand):
        val = sum(c['value'] for c in hand)
        aces = sum(1 for c in hand if c['name'] == 'Туз')
        while aces > 0 and val + 10 <= 21:
            val += 10
            aces -= 1
        return val

    def hand_str(self, hand):
        return ' + '.join(c['name'] for c in hand)

    def is_blackjack(self, hand):
        return len(hand) == 2 and self.hand_value(hand) == 21

    async def show_game(self, interaction):
        embed = discord.Embed(title='♠️ БЛЭКДЖЕК', color=discord.Color.blue())
        if self.state == 'betting':
            embed.description = '💰 Сделай ставку!'
            embed.add_field(name='Баланс', value=f'{get_balance(self.user_id)} монет', inline=True)
        elif self.state == 'playing':
            embed.add_field(name='🎴 Твои карты', value=f'{self.hand_str(self.player)}\n**Очки: {self.hand_value(self.player)}**', inline=False)
            embed.add_field(name='🎴 Карты дилера', value=f'{self.dealer[0]["name"]} + ❓', inline=False)
            embed.add_field(name='💰 Ставка', value=f'{self.bet} монет', inline=True)
        elif self.state == 'finished':
            pv, dv = self.hand_value(self.player), self.hand_value(self.dealer)
            embed.add_field(name='🎴 Твои карты', value=f'{self.hand_str(self.player)}\n**Очки: {pv}**', inline=False)
            embed.add_field(name='🎴 Карты дилера', value=f'{self.hand_str(self.dealer)}\n**Очки: {dv}**', inline=False)
            if pv > 21:
                result, winner = '❌ Перебор!', 'dealer'
            elif dv > 21:
                result, winner = '✅ Дилер перебрал!', 'player'
            elif pv > dv:
                result, winner = '✅ Выигрыш!', 'player'
            elif dv > pv:
                result, winner = '❌ Проигрыш!', 'dealer'
            else:
                result, winner = '🤝 Ничья!', 'draw'
            if winner == 'player':
                w = self.bet * 2
                set_balance(self.user_id, get_balance(self.user_id) + w)
                embed.add_field(name='💰 Выигрыш', value=f'+{w}', inline=True)
            elif winner == 'dealer':
                embed.add_field(name='💰 Проигрыш', value=f'-{self.bet}', inline=True)
            else:
                set_balance(self.user_id, get_balance(self.user_id) + self.bet)
                embed.add_field(name='💰 Возврат', value=f'{self.bet}', inline=True)
            embed.add_field(name='📊 Итог', value=result, inline=False)
        await interaction.response.edit_message(embed=embed, view=self)

    def start_game(self):
        self.state = 'playing'
        self.player = [self.get_card(), self.get_card()]
        self.dealer = [self.get_card(), self.get_card()]
        set_balance(self.user_id, get_balance(self.user_id) - self.bet)
        if self.is_blackjack(self.player) or self.is_blackjack(self.dealer):
            self.finish_game()

    def finish_game(self):
        self.state = 'finished'
        while self.hand_value(self.dealer) < 17:
            self.dealer.append(self.get_card())

    @discord.ui.button(label='💰 10', style=discord.ButtonStyle.green, custom_id='bj_10')
    async def bet_10(self, interaction, button):
        if self.state != 'betting':
            await interaction.response.send_message('⚠️ Игра началась!', ephemeral=True)
            return
        if get_balance(self.user_id) < 10:
            await interaction.response.send_message('❌ Мало монет!', ephemeral=True)
            return
        self.bet = 10
        self.start_game()
        await self.show_game(interaction)

    @discord.ui.button(label='💰 50', style=discord.ButtonStyle.green, custom_id='bj_50')
    async def bet_50(self, interaction, button):
        if self.state != 'betting':
            await interaction.response.send_message('⚠️ Игра началась!', ephemeral=True)
            return
        if get_balance(self.user_id) < 50:
            await interaction.response.send_message('❌ Мало монет!', ephemeral=True)
            return
        self.bet = 50
        self.start_game()
        await self.show_game(interaction)

    @discord.ui.button(label='💰 100', style=discord.ButtonStyle.green, custom_id='bj_100')
    async def bet_100(self, interaction, button):
        if self.state != 'betting':
            await interaction.response.send_message('⚠️ Игра началась!', ephemeral=True)
            return
        if get_balance(self.user_id) < 100:
            await interaction.response.send_message('❌ Мало монет!', ephemeral=True)
            return
        self.bet = 100
        self.start_game()
        await self.show_game(interaction)

    @discord.ui.button(label='🃏 Взять', style=discord.ButtonStyle.blurple, custom_id='bj_hit')
    async def hit(self, interaction, button):
        if self.state != 'playing':
            await interaction.response.send_message('⚠️ Игра закончена!', ephemeral=True)
            return
        self.player.append(self.get_card())
        if self.hand_value(self.player) >= 21:
            self.finish_game()
        await self.show_game(interaction)

    @discord.ui.button(label='⏹️ Стоп', style=discord.ButtonStyle.red, custom_id='bj_stand')
    async def stand(self, interaction, button):
        if self.state != 'playing':
            await interaction.response.send_message('⚠️ Игра закончена!', ephemeral=True)
            return
        self.finish_game()
        await self.show_game(interaction)

    @discord.ui.button(label='🔄 Новая', style=discord.ButtonStyle.gray, custom_id='bj_new')
    async def new_game(self, interaction, button):
        self.bet = 0
        self.player = []
        self.dealer = []
        self.state = 'betting'
        await self.show_game(interaction)

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id='bj_back')
    async def back_button(self, interaction, button):
        embed = discord.Embed(
            title='🎰 КАЗИНО',
            description='Рискни и выиграй! 🎲\n\n🎰 Слоты — x3-x10\n♠️ Блэкджек — x2\n🎯 Рулетка — x2/x36\n🎲 Крэпс — x2',
            color=discord.Color.gold()
        )
        await interaction.response.edit_message(embed=embed, view=CasinoView(self.user_id))

# ===============================
# ROULETTE VIEW
# ===============================

class RouletteView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=600)
        self.bet = 0

    @discord.ui.button(label='💰 10', style=discord.ButtonStyle.green, custom_id='roulette_10')
    async def bet_10(self, interaction, button):
        if get_balance(self.user_id) < 10:
            await interaction.response.send_message('❌ Мало монет!', ephemeral=True)
            return
        self.bet = 10
        await self.choose(interaction)

    @discord.ui.button(label='💰 50', style=discord.ButtonStyle.green, custom_id='roulette_50')
    async def bet_50(self, interaction, button):
        if get_balance(self.user_id) < 50:
            await interaction.response.send_message('❌ Мало монет!', ephemeral=True)
            return
        self.bet = 50
        await self.choose(interaction)

    @discord.ui.button(label='💰 100', style=discord.ButtonStyle.green, custom_id='roulette_100')
    async def bet_100(self, interaction, button):
        if get_balance(self.user_id) < 100:
            await interaction.response.send_message('❌ Мало монет!', ephemeral=True)
            return
        self.bet = 100
        await self.choose(interaction)

    async def choose(self, interaction):
        embed = discord.Embed(title='🎯 РУЛЕТКА', description='Выбери ставку', color=discord.Color.green())
        embed.add_field(name='💰 Ставка', value=f'{self.bet} монет', inline=True)
        view = RouletteChoiceView(self.user_id, self.bet)
        await interaction.response.edit_message(embed=embed, view=view)

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id='roulette_back')
    async def back_button(self, interaction, button):
        embed = discord.Embed(
            title='🎰 КАЗИНО',
            description='Рискни и выиграй! 🎲\n\n🎰 Слоты — x3-x10\n♠️ Блэкджек — x2\n🎯 Рулетка — x2/x36\n🎲 Крэпс — x2',
            color=discord.Color.gold()
        )
        await interaction.response.edit_message(embed=embed, view=CasinoView(self.user_id))

class RouletteChoiceView(BaseView):
    def __init__(self, user_id, bet):
        super().__init__(user_id, timeout=600)
        self.bet = bet

    @discord.ui.button(label='🔴 Красное', style=discord.ButtonStyle.danger, custom_id='roulette_red')
    async def red(self, interaction, button):
        await self.spin(interaction, 'красное')

    @discord.ui.button(label='⚫ Чёрное', style=discord.ButtonStyle.secondary, custom_id='roulette_black')
    async def black(self, interaction, button):
        await self.spin(interaction, 'чёрное')

    @discord.ui.button(label='🔢 Число', style=discord.ButtonStyle.blurple, custom_id='roulette_number')
    async def number(self, interaction, button):
        await interaction.response.send_modal(RouletteNumberModal(self.user_id, self.bet))

    async def spin(self, interaction, choice):
        try:
            set_balance(self.user_id, get_balance(self.user_id) - self.bet)
            num = random.randint(0, 36)
            color = 'красное' if num in [1,3,5,7,9,12,14,16,18,19,21,23,25,27,30,32,34,36] else 'чёрное' if num != 0 else 'зелёное'
            embed = discord.Embed(title='🎯 РУЛЕТКА', color=discord.Color.green())
            if choice == color:
                w = self.bet * 2
                set_balance(self.user_id, get_balance(self.user_id) + w)
                embed.description = f'🎉 Выпало **{num}** ({color})! +{w} монет!'
                embed.color = discord.Color.green()
            else:
                embed.description = f'😔 Выпало **{num}** ({color})! -{self.bet} монет.'
                embed.color = discord.Color.red()
            embed.add_field(name='💰 Баланс', value=f'{get_balance(self.user_id)} монет', inline=True)
            await interaction.response.edit_message(embed=embed, view=RouletteView(self.user_id))
        except:
            pass

class RouletteNumberModal(Modal, title='🎯 Выбери число'):
    def __init__(self, user_id, bet):
        super().__init__()
        self.user_id = user_id
        self.bet = bet

    number = TextInput(label='Число 0-36', placeholder='7', required=True, max_length=2)

    async def on_submit(self, interaction):
        try:
            num = int(self.number.value)
            if num < 0 or num > 36:
                await interaction.response.send_message('❌ Число от 0 до 36!', ephemeral=True)
                return
            set_balance(self.user_id, get_balance(self.user_id) - self.bet)
            result = random.randint(0, 36)
            embed = discord.Embed(title='🎯 РУЛЕТКА', color=discord.Color.green())
            if num == result:
                w = self.bet * 36
                set_balance(self.user_id, get_balance(self.user_id) + w)
                embed.description = f'🎉 Выпало **{result}**! +{w} монет!'
                embed.color = discord.Color.gold()
            else:
                embed.description = f'😔 Выпало **{result}**! -{self.bet} монет.'
                embed.color = discord.Color.red()
            embed.add_field(name='💰 Баланс', value=f'{get_balance(self.user_id)} монет', inline=True)
            await interaction.response.edit_message(embed=embed, view=RouletteView(self.user_id))
        except:
            pass

# ===============================
# CRAPS VIEW
# ===============================

class CrapsView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=600)
        self.bet = 0
        self.point = 0

    @discord.ui.button(label='💰 10', style=discord.ButtonStyle.green, custom_id='craps_10')
    async def bet_10(self, interaction, button):
        if get_balance(self.user_id) < 10:
            await interaction.response.send_message('❌ Мало монет!', ephemeral=True)
            return
        self.bet = 10
        await self.roll(interaction)

    @discord.ui.button(label='💰 50', style=discord.ButtonStyle.green, custom_id='craps_50')
    async def bet_50(self, interaction, button):
        if get_balance(self.user_id) < 50:
            await interaction.response.send_message('❌ Мало монет!', ephemeral=True)
            return
        self.bet = 50
        await self.roll(interaction)

    @discord.ui.button(label='💰 100', style=discord.ButtonStyle.green, custom_id='craps_100')
    async def bet_100(self, interaction, button):
        if get_balance(self.user_id) < 100:
            await interaction.response.send_message('❌ Мало монет!', ephemeral=True)
            return
        self.bet = 100
        await self.roll(interaction)

    async def roll(self, interaction):
        try:
            set_balance(self.user_id, get_balance(self.user_id) - self.bet)
            d1, d2 = random.randint(1, 6), random.randint(1, 6)
            total = d1 + d2
            embed = discord.Embed(title='🎲 КРЭПС', description=f'🎲 {d1} + {d2} = **{total}**', color=discord.Color.blue())
            if total in [7, 11]:
                w = self.bet * 2
                set_balance(self.user_id, get_balance(self.user_id) + w)
                embed.description += f'\n🎉 Выигрыш: {w} монет!'
                embed.color = discord.Color.green()
            elif total in [2, 3, 12]:
                embed.description += f'\n😔 Проигрыш: {self.bet} монет.'
                embed.color = discord.Color.red()
            else:
                self.point = total
                embed.description += f'\n🎯 Поинт: **{total}**! Бросай ещё!'
                embed.color = discord.Color.gold()
                view = CrapsPointView(self.user_id, self.bet, self.point)
                embed.add_field(name='💰 Баланс', value=f'{get_balance(self.user_id)} монет', inline=True)
                await interaction.response.edit_message(embed=embed, view=view)
                return
            embed.add_field(name='💰 Баланс', value=f'{get_balance(self.user_id)} монет', inline=True)
            await interaction.response.edit_message(embed=embed, view=self)
        except:
            pass

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id='craps_back')
    async def back_button(self, interaction, button):
        embed = discord.Embed(
            title='🎰 КАЗИНО',
            description='Рискни и выиграй! 🎲\n\n🎰 Слоты — x3-x10\n♠️ Блэкджек — x2\n🎯 Рулетка — x2/x36\n🎲 Крэпс — x2',
            color=discord.Color.gold()
        )
        await interaction.response.edit_message(embed=embed, view=CasinoView(self.user_id))

class CrapsPointView(BaseView):
    def __init__(self, user_id, bet, point):
        super().__init__(user_id, timeout=600)
        self.bet = bet
        self.point = point

    @discord.ui.button(label='🎲 Бросить', style=discord.ButtonStyle.green, custom_id='craps_roll')
    async def roll_again(self, interaction, button):
        try:
            d1, d2 = random.randint(1, 6), random.randint(1, 6)
            total = d1 + d2
            embed = discord.Embed(title='🎲 КРЭПС', description=f'🎲 {d1} + {d2} = **{total}**\nПоинт: **{self.point}**', color=discord.Color.blue())
            if total == self.point:
                w = self.bet * 2
                set_balance(self.user_id, get_balance(self.user_id) + w)
                embed.description += f'\n🎉 Выигрыш: {w} монет!'
                embed.color = discord.Color.green()
            elif total == 7:
                embed.description += f'\n😔 Проигрыш: {self.bet} монет.'
                embed.color = discord.Color.red()
            else:
                embed.description += f'\n⏳ Бросай ещё! Нужно {self.point} или 7.'
                embed.color = discord.Color.gold()
                embed.add_field(name='💰 Баланс', value=f'{get_balance(self.user_id)} монет', inline=True)
                await interaction.response.edit_message(embed=embed, view=self)
                return
            embed.add_field(name='💰 Баланс', value=f'{get_balance(self.user_id)} монет', inline=True)
            await interaction.response.edit_message(embed=embed, view=CrapsView(self.user_id))
        except:
            pass

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id='craps_back2')
    async def back_button(self, interaction, button):
        embed = discord.Embed(
            title='🎰 КАЗИНО',
            description='Рискни и выиграй! 🎲\n\n🎰 Слоты — x3-x10\n♠️ Блэкджек — x2\n🎯 Рулетка — x2/x36\n🎲 Крэпс — x2',
            color=discord.Color.gold()
        )
        await interaction.response.edit_message(embed=embed, view=CasinoView(self.user_id))

# ===============================
# АДМИН-МЕНЮ (ИСПРАВЛЕННОЕ)
# ===============================

class AdminMenuView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=600)

    async def interaction_check(self, interaction):
        try:
            if interaction.user.id != self.user_id:
                await interaction.response.send_message('❌ Не для тебя!', ephemeral=True)
                return False
            
            is_admin = interaction.user.guild_permissions.administrator
            is_mod = is_moderator(interaction.user.id, interaction.guild.id)
            
            if not (is_admin or is_mod):
                await interaction.response.send_message('❌ Нет прав! (нужен админ или модератор)', ephemeral=True)
                return False
            return True
        except Exception as e:
            print(f"Ошибка в interaction_check: {e}")
            await interaction.response.send_message('❌ Ошибка проверки прав!', ephemeral=True)
            return False

    @discord.ui.button(label='🔨 Бан', style=discord.ButtonStyle.danger, row=0)
    async def ban_button(self, interaction, button):
        try:
            await interaction.response.send_message(
                '📝 `!бан @пользователь причина`\n'
                'Пример: `!бан @Имя Спам`\n\n'
                '🔨 Бан пользователя с сервера',
                ephemeral=True
            )
        except Exception as e:
            print(f"Ошибка ban_button: {e}")

    @discord.ui.button(label='🚪 Кик', style=discord.ButtonStyle.danger, row=0)
    async def kick_button(self, interaction, button):
        try:
            await interaction.response.send_message(
                '📝 `!кик @пользователь причина`\n'
                'Пример: `!кик @Имя Нарушение`\n\n'
                '🚪 Кик пользователя с сервера',
                ephemeral=True
            )
        except Exception as e:
            print(f"Ошибка kick_button: {e}")

    @discord.ui.button(label='🔇 Мут', style=discord.ButtonStyle.danger, row=0)
    async def mute_button(self, interaction, button):
        try:
            await interaction.response.send_message(
                '📝 `!мут @пользователь время причина`\n'
                'Пример: `!мут @Имя 10м Флуд`\n\n'
                '🔇 Заглушить пользователя\n'
                '⏱️ Время: 1м, 5м, 10м, 30м, 1ч, 1д',
                ephemeral=True
            )
        except Exception as e:
            print(f"Ошибка mute_button: {e}")

    @discord.ui.button(label='🔊 Размут', style=discord.ButtonStyle.green, row=0)
    async def unmute_button(self, interaction, button):
        try:
            await interaction.response.send_message(
                '📝 `!размут @пользователь`\n'
                'Пример: `!размут @Имя`\n\n'
                '🔊 Снять заглушку с пользователя',
                ephemeral=True
            )
        except Exception as e:
            print(f"Ошибка unmute_button: {e}")

    @discord.ui.button(label='🎙️ Микрофон', style=discord.ButtonStyle.blurple, row=1)
    async def mic_button(self, interaction, button):
        try:
            await interaction.response.send_message(
                '📝 `!микрофон @пользователь on/off`\n'
                'Пример: `!микрофон @Имя off`\n\n'
                '🎙️ Включить/выключить микрофон в голосовом канале',
                ephemeral=True
            )
        except Exception as e:
            print(f"Ошибка mic_button: {e}")

    @discord.ui.button(label='📢 Переместить', style=discord.ButtonStyle.blurple, row=1)
    async def move_button(self, interaction, button):
        try:
            await interaction.response.send_message(
                '📝 `!переместить @пользователь #канал`\n'
                'Пример: `!переместить @Имя #Общий`\n\n'
                '📢 Переместить в другой голосовой канал',
                ephemeral=True
            )
        except Exception as e:
            print(f"Ошибка move_button: {e}")

    @discord.ui.button(label='🔊 Голосовые', style=discord.ButtonStyle.blurple, row=1)
    async def voice_button(self, interaction, button):
        try:
            await interaction.response.send_message(
                '📝 `!голосовые`\n\n'
                '🔊 Показать все голосовые каналы на сервере',
                ephemeral=True
            )
        except Exception as e:
            print(f"Ошибка voice_button: {e}")

    @discord.ui.button(label='⚠️ Предупреждение', style=discord.ButtonStyle.blurple, row=2)
    async def warn_button(self, interaction, button):
        try:
            await interaction.response.send_message(
                '📝 `!предупреждение @пользователь причина`\n'
                'Пример: `!предупреждение @Имя Нарушение`\n\n'
                '⚠️ Выдать предупреждение (3 = бан)',
                ephemeral=True
            )
        except Exception as e:
            print(f"Ошибка warn_button: {e}")

    @discord.ui.button(label='📋 Предупреждения', style=discord.ButtonStyle.blurple, row=2)
    async def warns_button(self, interaction, button):
        try:
            await interaction.response.send_message(
                '📝 `!предупреждения @пользователь`\n'
                'Пример: `!предупреждения @Имя`\n\n'
                '📋 Показать предупреждения пользователя',
                ephemeral=True
            )
        except Exception as e:
            print(f"Ошибка warns_button: {e}")

    @discord.ui.button(label='🧹 Очистить', style=discord.ButtonStyle.danger, row=2)
    async def clear_button(self, interaction, button):
        try:
            await interaction.response.send_message(
                '📝 `!очистить количество`\n'
                'Пример: `!очистить 50`\n\n'
                '🧹 Очистить сообщения в чате (макс 100)',
                ephemeral=True
            )
        except Exception as e:
            print(f"Ошибка clear_button: {e}")

    @discord.ui.button(label='👑 Дать модера', style=discord.ButtonStyle.blurple, row=3)
    async def add_mod_button(self, interaction, button):
        try:
            if not interaction.user.guild_permissions.administrator:
                await interaction.response.send_message('❌ Только для админов!', ephemeral=True)
                return
            await interaction.response.send_message(
                '📝 `!датьмод @пользователь`\n'
                'Пример: `!датьмод @Имя`\n\n'
                '👑 Выдать права модератора',
                ephemeral=True
            )
        except Exception as e:
            print(f"Ошибка add_mod_button: {e}")

    @discord.ui.button(label='🗑️ Снять модера', style=discord.ButtonStyle.danger, row=3)
    async def remove_mod_button(self, interaction, button):
        try:
            if not interaction.user.guild_permissions.administrator:
                await interaction.response.send_message('❌ Только для админов!', ephemeral=True)
                return
            await interaction.response.send_message(
                '📝 `!снятьмод @пользователь`\n'
                'Пример: `!снятьмод @Имя`\n\n'
                '🗑️ Снять права модератора',
                ephemeral=True
            )
        except Exception as e:
            print(f"Ошибка remove_mod_button: {e}")

    @discord.ui.button(label='👥 Модеры', style=discord.ButtonStyle.blurple, row=3)
    async def mods_button(self, interaction, button):
        try:
            await interaction.response.send_message(
                '📝 `!модеры`\n\n'
                '👥 Показать список всех модераторов на сервере',
                ephemeral=True
            )
        except Exception as e:
            print(f"Ошибка mods_button: {e}")

    # ====== РЯД 4: ЭКОНОМИКА (ТОЛЬКО 5 КНОПОК, НАЗАД УБРАЛ!) ======
    @discord.ui.button(label='💰 Выдать монеты', style=discord.ButtonStyle.green, row=4)
    async def give_money_button(self, interaction, button):
        try:
            if not interaction.user.guild_permissions.administrator:
                await interaction.response.send_message('❌ Только для админов!', ephemeral=True)
                return
            await interaction.response.send_message(
                '📝 `!выдать @пользователь сумма`\n'
                'Пример: `!выдать @Имя 500`\n\n'
                '💰 Выдать монеты пользователю',
                ephemeral=True
            )
        except Exception as e:
            print(f"Ошибка give_money_button: {e}")

    @discord.ui.button(label='🗑️ Забрать монеты', style=discord.ButtonStyle.danger, row=4)
    async def take_money_button(self, interaction, button):
        try:
            if not interaction.user.guild_permissions.administrator:
                await interaction.response.send_message('❌ Только для админов!', ephemeral=True)
                return
            await interaction.response.send_message(
                '📝 `!забрать @пользователь сумма`\n'
                'Пример: `!забрать @Имя 100`\n\n'
                '🗑️ Забрать монеты у пользователя',
                ephemeral=True
            )
        except Exception as e:
            print(f"Ошибка take_money_button: {e}")

    @discord.ui.button(label='🏪 Добавить предмет', style=discord.ButtonStyle.blurple, row=4)
    async def add_item_button(self, interaction, button):
        try:
            if not interaction.user.guild_permissions.administrator:
                await interaction.response.send_message('❌ Только для админов!', ephemeral=True)
                return
            await interaction.response.send_message(
                '📝 `!создать_предмет Название цена`\n'
                'Пример: `!создать_предмет Золотой_слиток 500`\n\n'
                '🏪 Добавить предмет в магазин',
                ephemeral=True
            )
        except Exception as e:
            print(f"Ошибка add_item_button: {e}")

    @discord.ui.button(label='🗑️ Удалить предмет', style=discord.ButtonStyle.danger, row=4)
    async def delete_item_button(self, interaction, button):
        try:
            if not interaction.user.guild_permissions.administrator:
                await interaction.response.send_message('❌ Только для админов!', ephemeral=True)
                return
            await interaction.response.send_message(
                '📝 `!удалить_предмет Название`\n'
                'Пример: `!удалить_предмет Золотой_слиток`\n\n'
                '🗑️ Удалить предмет из магазина',
                ephemeral=True
            )
        except Exception as e:
            print(f"Ошибка delete_item_button: {e}")

    @discord.ui.button(label='🗑️ Вайп', style=discord.ButtonStyle.danger, row=4)
    async def wipe_button(self, interaction, button):
        try:
            if not interaction.user.guild_permissions.administrator:
                await interaction.response.send_message('❌ Только для админов!', ephemeral=True)
                return
            embed = discord.Embed(
                title='⚠️ ПОДТВЕРЖДЕНИЕ',
                description='ВСЕ данные будут удалены!\n\n⚠️ **НЕЛЬЗЯ ОТМЕНИТЬ!**',
                color=discord.Color.red()
            )
            view = WipeConfirmView(self.user_id)
            await interaction.response.send_message(embed=embed, view=view, ephemeral=True)
        except Exception as e:
            print(f"Ошибка wipe_button: {e}")

    # КНОПКА НАЗАД УБРАНА! Теперь в ряду 4 ровно 5 кнопок.

# ===============================
# ЭКОНОМИКА КОМАНДЫ
# ===============================

@bot.command()
@commands.has_permissions(administrator=True)
async def создать_предмет(ctx, *, args: str):
    try:
        parts = args.rsplit(' ', 1)
        if len(parts) != 2:
            await ctx.send('❌ Используй: `!создать_предмет Название 100`')
            return
        name, price = parts[0].strip('"'), int(parts[1])
        cursor.execute('INSERT INTO shop (item_name, price) VALUES (?, ?)', (name, price))
        conn.commit()
        await ctx.send(f'✅ Предмет **{name}** добавлен за {price} монет!')
    except ValueError:
        await ctx.send('❌ Цена должна быть числом!')
    except sqlite3.IntegrityError:
        await ctx.send(f'⚠️ Предмет **{name}** уже существует.')

@bot.command()
@commands.has_permissions(administrator=True)
async def удалить_предмет(ctx, *, name: str):
    cursor.execute('DELETE FROM shop WHERE item_name = ?', (name,))
    conn.commit()
    await ctx.send(f'🗑️ Предмет **{name}** удалён.' if cursor.rowcount > 0 else f'❌ Предмет **{name}** не найден.')

@bot.command()
@commands.has_permissions(administrator=True)
async def выдать(ctx, member: discord.Member, amount: int):
    set_balance(member.id, get_balance(member.id) + amount)
    await ctx.send(f'✅ Выдано {amount} монет {member.mention}!')

@bot.command()
@commands.has_permissions(administrator=True)
async def забрать(ctx, member: discord.Member, amount: int):
    bal = get_balance(member.id)
    if bal < amount:
        await ctx.send(f'❌ У {member.mention} недостаточно монет.')
        return
    set_balance(member.id, bal - amount)
    await ctx.send(f'🗑️ Забрано {amount} монет у {member.mention}.')

@bot.command()
@commands.has_permissions(administrator=True)
async def вайп(ctx):
    embed = discord.Embed(
        title='⚠️ ПОДТВЕРЖДЕНИЕ',
        description='ВСЕ данные будут удалены!\n\n⚠️ **НЕЛЬЗЯ ОТМЕНИТЬ!**',
        color=discord.Color.red()
    )
    view = WipeConfirmView(ctx.author.id)
    await ctx.send(embed=embed, view=view)

# ===============================
# WIPE CONFIRM VIEW
# ===============================

class WipeConfirmView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=60)

    @discord.ui.button(label='✅ Подтвердить', style=discord.ButtonStyle.danger, custom_id='wipe_confirm')
    async def confirm(self, interaction, button):
        try:
            tables = ['users', 'inventory', 'shop', 'cooldowns', 'fishing_cooldowns', 'mine_cooldowns',
                      'hunting_cooldowns', 'hunting_weapons', 'hunting_camouflage', 'crafting_recipes',
                      'marriages', 'marriage_rings', 'marriage_proposals', 'marriage_gifts',
                      'blackjack_games', 'slot_cooldowns', 'casino_stats', 'divorce_stats', 'auction']
            for t in tables:
                try:
                    cursor.execute(f'DELETE FROM {t}')
                except:
                    pass
            conn.commit()
            embed = discord.Embed(title='🗑️ ВАЙП ВЫПОЛНЕН!', description='Все данные очищены!', color=discord.Color.green())
            await interaction.response.edit_message(embed=embed, view=None)
        except:
            pass

    @discord.ui.button(label='❌ Отмена', style=discord.ButtonStyle.secondary, custom_id='wipe_cancel')
    async def cancel(self, interaction, button):
        embed = discord.Embed(title='❌ ВАЙП ОТМЕНЁН', description='Данные не затронуты.', color=discord.Color.blue())
        await interaction.response.edit_message(embed=embed, view=None)

# ===============================
# ОСНОВНЫЕ КОМАНДЫ
# ===============================

@bot.command()
async def меню(ctx):
    embed = discord.Embed(
        title='🏠 **ХИЖИНА СОБОЛЯ**',
        description=f'Здравствуй, {ctx.author.mention}!\n'
                    f'Добро пожаловать в уютную хижину!\n\n'
                    f'🐾 Здесь ты можешь:\n'
                    f'• 🎣 Ловить рыбу (КД: 20 сек)\n'
                    f'• ⛏️ Копать руду (КД: 1 мин)\n'
                    f'• 🏹 Охотиться (КД: 15 мин)\n'
                    f'• 🔍 Искать металл (КД: 2 мин)\n'
                    f'• 🏭 Работать на заводе (КД: 30 сек)\n'
                    f'• 🎰 Играть в казино\n'
                    f'• 💍 Найти любовь\n'
                    f'• 🔨 Крафтить предметы\n'
                    f'• 🏪 Торговать на аукционе\n\n'
                    f'💰 Удачи в приключениях!',
        color=discord.Color.blue()
    )
    await ctx.send(embed=embed, view=MainMenuView(ctx.author.id))

@bot.command()
async def передать(ctx, member: discord.Member, amount: int):
    if amount <= 0:
        await ctx.send('❌ Сумма должна быть больше 0!')
        return
    if member.id == ctx.author.id:
        await ctx.send('❌ Нельзя передать самому себе!')
        return
    bal = get_balance(ctx.author.id)
    if bal < amount:
        await ctx.send(f'❌ Не хватает! Нужно {amount}, у тебя {bal}')
        return
    set_balance(ctx.author.id, bal - amount)
    set_balance(member.id, get_balance(member.id) + amount)
    await ctx.send(f'✅ Ты передал {amount} монет {member.mention}!')

@bot.command()
async def предложить(ctx, member: discord.Member):
    if member.id == ctx.author.id:
        await ctx.send('❌ Нельзя предложить себе!')
        return
    if is_married(ctx.author.id):
        await ctx.send('❌ Ты уже в браке!')
        return
    if is_married(member.id):
        await ctx.send(f'❌ {member.mention} уже в браке!')
        return
    bal = get_balance(ctx.author.id)
    if bal < 5000:
        await ctx.send(f'❌ Нужно 5000 монет, у тебя {bal}')
        return
    cursor.execute('SELECT * FROM marriage_proposals WHERE from_user = ? AND to_user = ? AND status = "pending"', 
                   (ctx.author.id, member.id))
    if cursor.fetchone():
        await ctx.send(f'⏳ Ты уже отправил предложение {member.mention}!')
        return
    cursor.execute('INSERT INTO marriage_proposals (from_user, to_user, proposal_date, status) VALUES (?, ?, ?, ?)',
                   (ctx.author.id, member.id, int(time.time()), 'pending'))
    conn.commit()
    embed = discord.Embed(
        title='💕 ПРЕДЛОЖЕНИЕ БРАКА!',
        description=f'{ctx.author.mention} предлагает тебе стать супругом/супругой! 💕',
        color=discord.Color.pink()
    )
    embed.add_field(name='💰 Стоимость', value='5000 монет (списывается у инициатора)', inline=True)
    view = MarriageProposalView(ctx.author.id, member.id)
    await ctx.send(f'{member.mention}', embed=embed, view=view)

@bot.command()
async def подарить(ctx, member: discord.Member, *, gift_type: str):
    if not is_married(ctx.author.id):
        await ctx.send('❌ Ты не в браке!')
        return
    if get_partner(ctx.author.id) != member.id:
        await ctx.send('❌ Это не твой супруг/супруга!')
        return
    gifts = {'цветы': (100, 5, '💐'), 'шоколад': (200, 10, '🍫'), 'игрушка': (500, 20, '🧸'),
             'кольцо': (1000, 30, '💍'), 'бриллиант': (5000, 100, '✨')}
    if gift_type not in gifts:
        await ctx.send(f'❌ Доступные подарки: {", ".join(gifts.keys())}')
        return
    price, love, emoji = gifts[gift_type]
    bal = get_balance(ctx.author.id)
    if bal < price:
        await ctx.send(f'❌ Нужно {price} монет, у тебя {bal}')
        return
    set_balance(ctx.author.id, bal - price)
    add_love_points(ctx.author.id, love)
    embed = discord.Embed(title='🎁 ПОДАРОК!',
                          description=f'{ctx.author.mention} подарил(а) {emoji} {gift_type} {member.mention}!',
                          color=discord.Color.green())
    embed.add_field(name='❤️ Очки любви', value=f'+{love}', inline=True)
    await ctx.send(embed=embed)

@bot.command()
async def развод(ctx, member: discord.Member):
    if not is_married(ctx.author.id):
        await ctx.send('❌ Ты не в браке!')
        return
    if get_partner(ctx.author.id) != member.id:
        await ctx.send('❌ Это не твой супруг/супруга!')
        return
    bal = get_balance(ctx.author.id)
    if bal < 5000:
        await ctx.send(f'❌ Нужно 5000 монет, у тебя {bal}')
        return
    set_balance(ctx.author.id, bal - 5000)
    success, msg = divorce(ctx.author.id)
    embed = discord.Embed(title='💔 РАЗВОД', description=f'{ctx.author.mention} и {member.mention} развелись.', color=discord.Color.red())
    embed.add_field(name='💰 Потрачено', value='5000 монет', inline=True)
    await ctx.send(embed=embed)

@bot.command()
async def супруг(ctx):
    if not is_married(ctx.author.id):
        await ctx.send('❌ Ты не в браке!')
        return
    partner = get_partner(ctx.author.id)
    try:
        pu = await bot.fetch_user(partner)
        pname = pu.name
    except:
        pname = f'ID: {partner}'
    love = get_love_points(ctx.author.id)
    dur = get_marriage_duration(ctx.author.id)
    days = dur // 86400
    ring = get_marriage_ring(ctx.author.id)
    rd = RING_TYPES[ring['type']]
    embed = discord.Embed(title='💍 ТВОЙ СУПРУГ', color=discord.Color.gold())
    embed.add_field(name='👤 Имя', value=pname, inline=True)
    embed.add_field(name='💍 Кольцо', value=rd['name'], inline=True)
    embed.add_field(name='❤️ Любовь', value=love, inline=True)
    embed.add_field(name='⏳ Вместе', value=f'{days} дней', inline=True)
    await ctx.send(embed=embed)

# ===============================
# ЗАВОД (ФАБРИКА)
# ===============================

@bot.command()
async def завод(ctx):
    embed = discord.Embed(
        title='🏭 ЗАВОД',
        description='Работай и получай доход! 🔧\n\n⏳ Кулдаун: 30 секунд\n💰 Зарплата: 20-60 монет\n📈 Пассивный доход',
        color=discord.Color.blue()
    )
    await ctx.send(embed=embed, view=FactoryView(ctx.author.id))

class FactoryView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=600)

    @discord.ui.button(label='🏭 Работать', style=discord.ButtonStyle.green, custom_id='factory_work')
    async def work_button(self, interaction, button):
        try:
            user_id = self.user_id
            cursor.execute('SELECT last_claim FROM cooldowns WHERE user_id = ?', (user_id,))
            res = cursor.fetchone()
            now = int(time.time())
            
            if res and now - res[0] < 30:
                rem = 30 - (now - res[0])
                await interaction.response.edit_message(content=f'⏳ Подожди **{rem} сек**', view=self)
                return
            
            salary = random.randint(20, 60)
            set_balance(user_id, get_balance(user_id) + salary)
            
            cursor.execute('SELECT total_earned FROM cooldowns WHERE user_id = ?', (user_id,))
            res2 = cursor.fetchone()
            if res2:
                cursor.execute('UPDATE cooldowns SET total_earned = ?, last_claim = ? WHERE user_id = ?', 
                             (res2[0] + salary, now, user_id))
            else:
                cursor.execute('INSERT INTO cooldowns (user_id, total_earned, last_claim) VALUES (?, ?, ?)',
                             (user_id, salary, now))
            conn.commit()
            
            embed = discord.Embed(
                title='🏭 РАБОТА НА ЗАВОДЕ',
                description=f'Ты отработал смену и получил **{salary}** монет!',
                color=discord.Color.blue()
            )
            embed.add_field(name='💰 Заработано за всё время', value=f'{cursor.execute("SELECT total_earned FROM cooldowns WHERE user_id = ?", (user_id,)).fetchone()[0]} монет', inline=True)
            embed.add_field(name='💰 Текущий баланс', value=f'{get_balance(user_id)} монет', inline=True)
            embed.set_footer(text='⏳ Следующая смена через 30 секунд')
            
            await interaction.response.edit_message(embed=embed, view=self)
        except Exception as e:
            print(f"Ошибка: {e}")

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id='factory_back')
    async def back_button(self, interaction, button):
        embed = discord.Embed(
            title='🏭 ЗАВОД',
            description='Работай и получай доход! 🔧\n\n⏳ Кулдаун: 30 секунд\n💰 Зарплата: 20-60 монет\n📈 Пассивный доход',
            color=discord.Color.blue()
        )
        await interaction.response.edit_message(embed=embed, view=MainMenuView(self.user_id))
        
# ===============================
# СИСТЕМА МОДЕРАТОРОВ
# ===============================

def is_moderator(user_id, guild_id):
    cursor.execute('SELECT user_id FROM moderators WHERE user_id = ? AND guild_id = ?', (user_id, guild_id))
    return cursor.fetchone() is not None

def add_moderator(user_id, guild_id, added_by):
    cursor.execute('''
        INSERT INTO moderators (user_id, guild_id, added_by, added_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET guild_id = ?, added_by = ?, added_at = ?
    ''', (user_id, guild_id, added_by, int(time.time()), guild_id, added_by, int(time.time())))
    conn.commit()
    return True

def remove_moderator(user_id, guild_id):
    cursor.execute('DELETE FROM moderators WHERE user_id = ? AND guild_id = ?', (user_id, guild_id))
    conn.commit()
    return cursor.rowcount > 0

def get_moderators(guild_id):
    cursor.execute('SELECT user_id, added_by, added_at FROM moderators WHERE guild_id = ?', (guild_id,))
    return cursor.fetchall()

# ===============================
# КОМАНДЫ ДЛЯ МОДЕРАТОРОВ
# ===============================

@bot.command()
@commands.has_permissions(administrator=True)
async def датьмод(ctx, member: discord.Member):
    """Выдать права модератора (только для админов)"""
    if is_moderator(member.id, ctx.guild.id):
        await ctx.send(f'❌ {member.mention} уже является модератором!')
        return
    
    add_moderator(member.id, ctx.guild.id, ctx.author.id)
    embed = discord.Embed(
        title='✅ МОДЕРАТОР ВЫДАН',
        description=f'{member.mention} теперь модератор!\n\n👤 Выдал: {ctx.author.mention}\n🕐 Время: <t:{int(time.time())}>',
        color=discord.Color.green()
    )
    await ctx.send(embed=embed)

@bot.command()
@commands.has_permissions(administrator=True)
async def снятьмод(ctx, member: discord.Member):
    """Снять права модератора (только для админов)"""
    if not is_moderator(member.id, ctx.guild.id):
        await ctx.send(f'❌ {member.mention} не является модератором!')
        return
    
    if remove_moderator(member.id, ctx.guild.id):
        embed = discord.Embed(
            title='🗑️ МОДЕРАТОР СНЯТ',
            description=f'{member.mention} больше не модератор!\n\n👤 Снял: {ctx.author.mention}',
            color=discord.Color.red()
        )
        await ctx.send(embed=embed)

@bot.command()
async def модеры(ctx):
    """Показать список модераторов"""
    mods = get_moderators(ctx.guild.id)
    
    if not mods:
        await ctx.send('📭 На этом сервере нет модераторов!')
        return
    
    embed = discord.Embed(
        title='👥 СПИСОК МОДЕРАТОРОВ',
        description=f'Всего: {len(mods)}',
        color=discord.Color.blue()
    )
    
    for user_id, added_by, added_at in mods:
        try:
            user = await bot.fetch_user(user_id)
            name = user.name
        except:
            name = f'ID: {user_id}'
        
        try:
            adder = await bot.fetch_user(added_by)
            adder_name = adder.name
        except:
            adder_name = f'ID: {added_by}'
        
        embed.add_field(
            name=name,
            value=f'👤 Выдал: {adder_name}\n🕐 <t:{added_at}:R>',
            inline=False
        )
    
    await ctx.send(embed=embed)

# ===============================
# ПРОВЕРКА ПРАВ ДЛЯ КОМАНД
# ===============================

def has_mod_perms(ctx):
    """Проверка: админ или модератор"""
    if ctx.author.guild_permissions.administrator:
        return True
    return is_moderator(ctx.author.id, ctx.guild.id)

# ===============================
# ПЕРЕДЕЛАННЫЕ АДМИН КОМАНДЫ (теперь и для модераторов)
# ===============================

@bot.command()
async def бан(ctx, member: discord.Member, *, reason="Не указана"):
    """Забанить пользователя (админ/модератор)"""
    if not has_mod_perms(ctx):
        await ctx.send('❌ У тебя нет прав! (нужен админ или модератор)')
        return
    
    if ctx.author.top_role <= member.top_role and ctx.author.id != ctx.guild.owner_id:
        await ctx.send('❌ Ты не можешь забанить этого пользователя!')
        return
    
    try:
        await member.ban(reason=f"{reason} (бан выдал: {ctx.author.name})")
        embed = discord.Embed(
            title='🔨 БАН',
            description=f'{member.mention} забанен!',
            color=discord.Color.red()
        )
        embed.add_field(name='👤 Кто забанил', value=ctx.author.mention, inline=True)
        embed.add_field(name='📝 Причина', value=reason, inline=True)
        await ctx.send(embed=embed)
    except Exception as e:
        await ctx.send(f'❌ Ошибка: {e}')

@bot.command()
async def кик(ctx, member: discord.Member, *, reason="Не указана"):
    """Кикнуть пользователя (админ/модератор)"""
    if not has_mod_perms(ctx):
        await ctx.send('❌ У тебя нет прав! (нужен админ или модератор)')
        return
    
    if ctx.author.top_role <= member.top_role and ctx.author.id != ctx.guild.owner_id:
        await ctx.send('❌ Ты не можешь кикнуть этого пользователя!')
        return
    
    try:
        await member.kick(reason=f"{reason} (кик выдал: {ctx.author.name})")
        embed = discord.Embed(
            title='🚪 КИК',
            description=f'{member.mention} кикнут!',
            color=discord.Color.orange()
        )
        embed.add_field(name='👤 Кто кикнул', value=ctx.author.mention, inline=True)
        embed.add_field(name='📝 Причина', value=reason, inline=True)
        await ctx.send(embed=embed)
    except Exception as e:
        await ctx.send(f'❌ Ошибка: {e}')

@bot.command()
async def мут(ctx, member: discord.Member, time: str, *, reason="Не указана"):
    """Заглушить пользователя (админ/модератор)"""
    if not has_mod_perms(ctx):
        await ctx.send('❌ У тебя нет прав! (нужен админ или модератор)')
        return
    
    if ctx.author.top_role <= member.top_role and ctx.author.id != ctx.guild.owner_id:
        await ctx.send('❌ Ты не можешь замутить этого пользователя!')
        return
    
    try:
        mute_role = discord.utils.get(ctx.guild.roles, name="Muted")
        if not mute_role:
            mute_role = await ctx.guild.create_role(name="Muted")
            for channel in ctx.guild.channels:
                await channel.set_permissions(mute_role, send_messages=False, speak=False)
        
        time_seconds = {'с': 1, 'м': 60, 'ч': 3600, 'д': 86400, 'н': 604800}
        unit = time[-1]
        amount = int(time[:-1])
        duration = amount * time_seconds.get(unit, 60)
        
        await member.add_roles(mute_role, reason=reason)
        cursor.execute('UPDATE users SET is_muted = 1 WHERE user_id = ?', (member.id,))
        conn.commit()
        
        embed = discord.Embed(
            title='🔇 МУТ',
            description=f'{member.mention} заглушен на {time}!',
            color=discord.Color.red()
        )
        embed.add_field(name='👤 Кто замутил', value=ctx.author.mention, inline=True)
        embed.add_field(name='⏱️ Время', value=time, inline=True)
        embed.add_field(name='📝 Причина', value=reason, inline=True)
        await ctx.send(embed=embed)
        
        await asyncio.sleep(duration)
        await member.remove_roles(mute_role)
        cursor.execute('UPDATE users SET is_muted = 0 WHERE user_id = ?', (member.id,))
        conn.commit()
        await ctx.send(f'🔊 {member.mention} размучен автоматически!')
    except Exception as e:
        await ctx.send(f'❌ Ошибка: {e}')

@bot.command()
async def размут(ctx, member: discord.Member):
    """Снять заглушку (админ/модератор)"""
    if not has_mod_perms(ctx):
        await ctx.send('❌ У тебя нет прав! (нужен админ или модератор)')
        return
    
    try:
        mute_role = discord.utils.get(ctx.guild.roles, name="Muted")
        if mute_role in member.roles:
            await member.remove_roles(mute_role)
            cursor.execute('UPDATE users SET is_muted = 0 WHERE user_id = ?', (member.id,))
            conn.commit()
            
            embed = discord.Embed(
                title='🔊 РАЗМУТ',
                description=f'{member.mention} размучен!',
                color=discord.Color.green()
            )
            embed.add_field(name='👤 Кто размутил', value=ctx.author.mention, inline=True)
            await ctx.send(embed=embed)
        else:
            await ctx.send(f'❌ {member.mention} не в муте!')
    except Exception as e:
        await ctx.send(f'❌ Ошибка: {e}')

@bot.command()
async def предупреждение(ctx, member: discord.Member, *, reason="Не указана"):
    """Выдать предупреждение (админ/модератор)"""
    if not has_mod_perms(ctx):
        await ctx.send('❌ У тебя нет прав! (нужен админ или модератор)')
        return
    
    if ctx.author.top_role <= member.top_role and ctx.author.id != ctx.guild.owner_id:
        await ctx.send('❌ Ты не можешь выдать предупреждение этому пользователю!')
        return
    
    try:
        cursor.execute('SELECT warnings FROM users WHERE user_id = ?', (member.id,))
        res = cursor.fetchone()
        if res:
            warns = res[0] + 1
            cursor.execute('UPDATE users SET warnings = ? WHERE user_id = ?', (warns, member.id))
        else:
            warns = 1
            cursor.execute('INSERT INTO users (user_id, warnings) VALUES (?, ?)', (member.id, warns))
        conn.commit()
        
        embed = discord.Embed(
            title='⚠️ ПРЕДУПРЕЖДЕНИЕ',
            description=f'{member.mention} получил предупреждение #{warns}!',
            color=discord.Color.orange()
        )
        embed.add_field(name='👤 Кто выдал', value=ctx.author.mention, inline=True)
        embed.add_field(name='📝 Причина', value=reason, inline=True)
        embed.add_field(name='📊 Всего предупреждений', value=f'{warns}/3', inline=True)
        await ctx.send(embed=embed)
        
        if warns >= 3:
            await member.ban(reason=f"3 предупреждения: {reason}")
            await ctx.send(f'🔨 {member.mention} забанен за 3 предупреждения!')
    except Exception as e:
        await ctx.send(f'❌ Ошибка: {e}')

@bot.command()
async def предупреждения(ctx, member: discord.Member):
    """Показать количество предупреждений"""
    if not has_mod_perms(ctx):
        await ctx.send('❌ У тебя нет прав! (нужен админ или модератор)')
        return
    
    try:
        cursor.execute('SELECT warnings FROM users WHERE user_id = ?', (member.id,))
        res = cursor.fetchone()
        warns = res[0] if res else 0
        
        embed = discord.Embed(
            title='📋 ПРЕДУПРЕЖДЕНИЯ',
            description=f'{member.mention}',
            color=discord.Color.blue()
        )
        embed.add_field(name='📊 Количество', value=f'{warns}/3', inline=True)
        if warns >= 3:
            embed.add_field(name='⚠️ Статус', value='🔴 Забанен за превышение лимита', inline=True)
        await ctx.send(embed=embed)
    except Exception as e:
        await ctx.send(f'❌ Ошибка: {e}')

@bot.command()
async def очистить(ctx, amount: int):
    """Очистить сообщения (админ/модератор)"""
    if not has_mod_perms(ctx):
        await ctx.send('❌ У тебя нет прав! (нужен админ или модератор)')
        return
    
    try:
        if amount > 100:
            amount = 100
        await ctx.channel.purge(limit=amount + 1)
        
        embed = discord.Embed(
            title='🧹 ОЧИСТКА',
            description=f'Удалено {amount} сообщений!',
            color=discord.Color.green()
        )
        embed.add_field(name='👤 Кто очистил', value=ctx.author.mention, inline=True)
        await ctx.send(embed=embed, delete_after=5)
    except Exception as e:
        await ctx.send(f'❌ Ошибка: {e}')

@bot.command()
async def голосовые(ctx):
    """Показать все голосовые каналы (админ/модератор)"""
    if not has_mod_perms(ctx):
        await ctx.send('❌ У тебя нет прав! (нужен админ или модератор)')
        return
    
    embed = discord.Embed(
        title='🔊 ГОЛОСОВЫЕ КАНАЛЫ',
        description='Список голосовых каналов на сервере',
        color=discord.Color.blue()
    )
    
    for channel in ctx.guild.voice_channels:
        members = len(channel.members)
        embed.add_field(
            name=f'🔊 {channel.name}',
            value=f'👥 {members} участников\n🆔 {channel.id}',
            inline=True
        )
    
    await ctx.send(embed=embed)

@bot.command()
async def микрофон(ctx, member: discord.Member, state: str):
    """Включить/выключить микрофон (админ/модератор)"""
    if not has_mod_perms(ctx):
        await ctx.send('❌ У тебя нет прав! (нужен админ или модератор)')
        return
    
    if ctx.author.top_role <= member.top_role and ctx.author.id != ctx.guild.owner_id:
        await ctx.send('❌ Ты не можешь управлять микрофоном этого пользователя!')
        return
    
    try:
        if member.voice and member.voice.channel:
            if state.lower() == 'off':
                await member.edit(mute=True)
                embed = discord.Embed(
                    title='🎙️ МИКРОФОН ВЫКЛЮЧЕН',
                    description=f'Микрофон {member.mention} выключен!',
                    color=discord.Color.red()
                )
                embed.add_field(name='👤 Кто выключил', value=ctx.author.mention, inline=True)
                await ctx.send(embed=embed)
            elif state.lower() == 'on':
                await member.edit(mute=False)
                embed = discord.Embed(
                    title='🎙️ МИКРОФОН ВКЛЮЧЕН',
                    description=f'Микрофон {member.mention} включен!',
                    color=discord.Color.green()
                )
                embed.add_field(name='👤 Кто включил', value=ctx.author.mention, inline=True)
                await ctx.send(embed=embed)
            else:
                await ctx.send('❌ Используй: `!микрофон @пользователь on/off`')
        else:
            await ctx.send(f'❌ {member.mention} не в голосовом канале!')
    except Exception as e:
        await ctx.send(f'❌ Ошибка: {e}')

@bot.command()
async def переместить(ctx, member: discord.Member, channel: discord.VoiceChannel):
    """Переместить в другой голосовой канал (админ/модератор)"""
    if not has_mod_perms(ctx):
        await ctx.send('❌ У тебя нет прав! (нужен админ или модератор)')
        return
    
    if ctx.author.top_role <= member.top_role and ctx.author.id != ctx.guild.owner_id:
        await ctx.send('❌ Ты не можешь переместить этого пользователя!')
        return
    
    try:
        if member.voice:
            await member.move_to(channel)
            embed = discord.Embed(
                title='📢 ПЕРЕМЕЩЕНИЕ',
                description=f'{member.mention} перемещён в {channel.mention}!',
                color=discord.Color.blue()
            )
            embed.add_field(name='👤 Кто переместил', value=ctx.author.mention, inline=True)
            await ctx.send(embed=embed)
        else:
            await ctx.send(f'❌ {member.mention} не в голосовом канале!')
    except Exception as e:
        await ctx.send(f'❌ Ошибка: {e}')

# ===============================
# ЗАПУСК БОТА
# ===============================

if __name__ == "__main__":
    try:
        bot.run(TOKEN)
    except Exception as e:
        print(f"❌ Ошибка: {e}")