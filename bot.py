import discord
from discord.ext import commands
from discord.ui import View, Button, Modal, TextInput
import sqlite3
import time
import random
import os

# ТОКЕН БЕРЁМ ИЗ ПЕРЕМЕННЫХ ОКРУЖЕНИЯ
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
    balance INTEGER DEFAULT 0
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

conn.commit()

# Добавляем недостающие колонки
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

def update_fishing_stat(user_id, fish_name):
    cursor.execute('SELECT total_caught, best_fish FROM fishing_cooldowns WHERE user_id = ?', (user_id,))
    res = cursor.fetchone()
    if res:
        total, best = res
        cursor.execute('UPDATE fishing_cooldowns SET total_caught = ? WHERE user_id = ?', (total + 1, user_id))
        if not best or fish_name not in best:
            cursor.execute('UPDATE fishing_cooldowns SET best_fish = ? WHERE user_id = ?', (fish_name, user_id))
    else:
        cursor.execute('INSERT INTO fishing_cooldowns (user_id, total_caught, best_fish) VALUES (?, ?, ?)', 
                       (user_id, 1, fish_name))
    conn.commit()

def update_mine_stat(user_id, ore_name):
    cursor.execute('SELECT total_mined, best_ore FROM mine_cooldowns WHERE user_id = ?', (user_id,))
    res = cursor.fetchone()
    if res:
        total, best = res
        cursor.execute('UPDATE mine_cooldowns SET total_mined = ? WHERE user_id = ?', (total + 1, user_id))
        if not best or ore_name not in best:
            cursor.execute('UPDATE mine_cooldowns SET best_ore = ? WHERE user_id = ?', (ore_name, user_id))
    else:
        cursor.execute('INSERT INTO mine_cooldowns (user_id, total_mined, best_ore) VALUES (?, ?, ?)', 
                       (user_id, 1, ore_name))
    conn.commit()

def update_hunt_stat(user_id, trophy):
    cursor.execute('SELECT total_hunts, best_trophy FROM hunting_cooldowns WHERE user_id = ?', (user_id,))
    res = cursor.fetchone()
    if res:
        total, best = res
        cursor.execute('UPDATE hunting_cooldowns SET total_hunts = ? WHERE user_id = ?', (total + 1, user_id))
        if not best or trophy not in best:
            cursor.execute('UPDATE hunting_cooldowns SET best_trophy = ? WHERE user_id = ?', (trophy, user_id))
    else:
        cursor.execute('INSERT INTO hunting_cooldowns (user_id, total_hunts, best_trophy) VALUES (?, ?, ?)', 
                       (user_id, 1, trophy))
    conn.commit()

def update_casino_stat(user_id, bet, win):
    cursor.execute('SELECT total_bet, total_won, biggest_win FROM casino_stats WHERE user_id = ?', (user_id,))
    res = cursor.fetchone()
    if res:
        total_bet, total_won, biggest = res
        cursor.execute('UPDATE casino_stats SET total_bet = ?, total_won = ?, biggest_win = ? WHERE user_id = ?',
                       (total_bet + bet, total_won + win, max(biggest, win), user_id))
    else:
        cursor.execute('INSERT INTO casino_stats (user_id, total_bet, total_won, biggest_win) VALUES (?, ?, ?, ?)',
                       (user_id, bet, win, win))
    conn.commit()

def update_divorce_stat(user_id):
    cursor.execute('SELECT divorces FROM divorce_stats WHERE user_id = ?', (user_id,))
    res = cursor.fetchone()
    if res:
        cursor.execute('UPDATE divorce_stats SET divorces = ? WHERE user_id = ?', (res[0] + 1, user_id))
    else:
        cursor.execute('INSERT INTO divorce_stats (user_id, divorces) VALUES (?, ?)', (user_id, 1))
    conn.commit()

@bot.event
async def on_ready():
    print(f'✅ Бот {bot.user} запущен!')
    await bot.change_presence(activity=discord.Game(name='🏠 Хижина Соболя'))

# ===============================
# ДАННЫЕ ДЛЯ РЫБАЛКИ
# ===============================

ROD_RARITIES = {
    'Обычная удочка': {'price': 100, 'tier': 1, 'desc': 'Простая удочка для начинающих рыболовов'},
    'Необычная удочка': {'price': 300, 'tier': 2, 'desc': 'Удочка с улучшенным кастингом'},
    'Редкая удочка': {'price': 800, 'tier': 3, 'desc': 'Профессиональная удочка с карбоновым удилищем'},
    'Супер-редкая удочка': {'price': 2000, 'tier': 4, 'desc': 'Элитная удочка с титановыми кольцами'},
    'Эпическая удочка': {'price': 5000, 'tier': 5, 'desc': 'Легендарная удочка мастеров рыбалки'},
    'Мифическая удочка': {'price': 12000, 'tier': 6, 'desc': 'Удочка из мифических материалов, ловит редчайшую рыбу'},
    'Легендарная удочка': {'price': 30000, 'tier': 7, 'desc': 'Невероятная удочка, созданная богами'},
    'Трофейная удочка': {'price': 75000, 'tier': 8, 'desc': 'Удочка для настоящих легенд, ловит всё!'}
}

ROD_DURABILITY = {
    'Обычная удочка': 40,
    'Необычная удочка': 80,
    'Редкая удочка': 120,
    'Супер-редкая удочка': 400,
    'Эпическая удочка': 700,
    'Мифическая удочка': 1300,
    'Легендарная удочка': float('inf'),
    'Трофейная удочка': float('inf')
}

FISH = [
    {'name': 'Окунь', 'rarity': 'Обычная', 'value': 2, 'tier': 1, 'desc': 'Популярная рыба, водится повсюду'},
    {'name': 'Плотва', 'rarity': 'Обычная', 'value': 2, 'tier': 1, 'desc': 'Неприхотливая рыба, хороший улов'},
    {'name': 'Карась', 'rarity': 'Обычная', 'value': 1, 'tier': 1, 'desc': 'Живучая рыба, легко ловится'},
    {'name': 'Линь', 'rarity': 'Обычная', 'value': 3, 'tier': 1, 'desc': 'Ценная рыба для начинающих'},
    {'name': 'Судак', 'rarity': 'Необычная', 'value': 5, 'tier': 2, 'desc': 'Хищная рыба, ценится гурманами'},
    {'name': 'Щука', 'rarity': 'Необычная', 'value': 6, 'tier': 2, 'desc': 'Опасный хищник, вкусное мясо'},
    {'name': 'Лещ', 'rarity': 'Необычная', 'value': 4, 'tier': 2, 'desc': 'Крупная рыба, отличный трофей'},
    {'name': 'Сазан', 'rarity': 'Редкая', 'value': 10, 'tier': 3, 'desc': 'Престижная рыба для рыболовов'},
    {'name': 'Форель', 'rarity': 'Редкая', 'value': 12, 'tier': 3, 'desc': 'Деликатесная рыба, ценится везде'},
    {'name': 'Осётр', 'rarity': 'Супер-редкая', 'value': 25, 'tier': 4, 'desc': 'Царская рыба, источник чёрной икры'},
    {'name': 'Сом-гигант', 'rarity': 'Эпическая', 'value': 40, 'tier': 5, 'desc': 'Речной монстр, ловится только лучшими'},
    {'name': 'Золотая форель', 'rarity': 'Мифическая', 'value': 100, 'tier': 6, 'desc': 'Мифическая рыба, приносящая удачу'},
    {'name': 'Рыба-меч', 'rarity': 'Легендарная', 'value': 250, 'tier': 7, 'desc': 'Океанский хищник, легендарный улов'},
    {'name': 'Золотая рыбка', 'rarity': 'Трофейная', 'value': 1000, 'tier': 8, 'desc': 'Исполняет желания! Ну или нет...'},
    {'name': 'Старый сапог', 'rarity': 'Мусор', 'value': 1, 'tier': 0, 'desc': 'Ну и улов... Хотя бы смешно'},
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

def get_user_rod(user_id):
    for rod_name in ROD_RARITIES.keys():
        if has_item(user_id, rod_name):
            durability = get_item_durability(user_id, rod_name)
            if durability == -1 or durability > 0:
                return rod_name
    return None

# ===============================
# ДАННЫЕ ДЛЯ ШАХТЫ
# ===============================

PICKAXE_RARITIES = {
    'Обычная кирка': {'price': 150, 'tier': 1, 'desc': 'Простая кирка для начинающих шахтёров'},
    'Необычная кирка': {'price': 400, 'tier': 2, 'desc': 'Укреплённая кирка с хорошим лезвием'},
    'Редкая кирка': {'price': 1000, 'tier': 3, 'desc': 'Профессиональная кирка для настоящих старателей'},
    'Супер-редкая кирка': {'price': 2500, 'tier': 4, 'desc': 'Элитная кирка из высокопрочной стали'},
    'Эпическая кирка': {'price': 6000, 'tier': 5, 'desc': 'Кирка легендарных шахтёров, находит много руды'},
    'Мифическая кирка': {'price': 14000, 'tier': 6, 'desc': 'Кирка с мифической силой, открывает богатые жилы'},
    'Легендарная кирка': {'price': 35000, 'tier': 7, 'desc': 'Создана богами для добычи драгоценностей'},
    'Трофейная кирка': {'price': 85000, 'tier': 8, 'desc': 'Ультимативная кирка, находит всё и сразу!'}
}

PICKAXE_DURABILITY = {
    'Обычная кирка': 50,
    'Необычная кирка': 100,
    'Редкая кирка': 150,
    'Супер-редкая кирка': 500,
    'Эпическая кирка': 800,
    'Мифическая кирка': float('inf'),
    'Легендарная кирка': float('inf'),
    'Трофейная кирка': float('inf')
}

ORES = [
    {'name': 'Уголь', 'rarity': 'Обычная', 'value': 3, 'tier': 1, 'desc': 'Чёрное золото, всегда пригодится'},
    {'name': 'Медь', 'rarity': 'Обычная', 'value': 4, 'tier': 1, 'desc': 'Популярный металл для крафта'},
    {'name': 'Железо', 'rarity': 'Обычная', 'value': 5, 'tier': 1, 'desc': 'Основа цивилизации, ценный металл'},
    {'name': 'Серебро', 'rarity': 'Необычная', 'value': 8, 'tier': 2, 'desc': 'Благородный металл, красиво блестит'},
    {'name': 'Золото', 'rarity': 'Необычная', 'value': 10, 'tier': 2, 'desc': 'Царь металлов, ценность вне времени'},
    {'name': 'Платина', 'rarity': 'Необычная', 'value': 12, 'tier': 2, 'desc': 'Редкий металл, дороже золота'},
    {'name': 'Рубин', 'rarity': 'Редкая', 'value': 20, 'tier': 3, 'desc': 'Красный камень, символ страсти'},
    {'name': 'Сапфир', 'rarity': 'Редкая', 'value': 22, 'tier': 3, 'desc': 'Синий камень, символ мудрости'},
    {'name': 'Изумруд', 'rarity': 'Редкая', 'value': 25, 'tier': 3, 'desc': 'Зелёный камень, символ надежды'},
    {'name': 'Алмаз', 'rarity': 'Супер-редкая', 'value': 40, 'tier': 4, 'desc': 'Король драгоценностей, прочнейший камень'},
    {'name': 'Кварц', 'rarity': 'Эпическая', 'value': 60, 'tier': 5, 'desc': 'Магический камень, хранит энергию'},
    {'name': 'Мифрил', 'rarity': 'Мифическая', 'value': 120, 'tier': 6, 'desc': 'Легчайший металл, невероятно прочный'},
    {'name': 'Адамантий', 'rarity': 'Легендарная', 'value': 300, 'tier': 7, 'desc': 'Непробиваемый металл богов'},
    {'name': 'Звёздный камень', 'rarity': 'Трофейная', 'value': 600, 'tier': 8, 'desc': 'Упал с неба, несёт космическую силу'},
    {'name': 'Камень', 'rarity': 'Мусор', 'value': 1, 'tier': 0, 'desc': 'Обычный камень, можно использовать для постройки'},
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

def get_user_pickaxe(user_id):
    for pickaxe_name in PICKAXE_RARITIES.keys():
        if has_item(user_id, pickaxe_name):
            durability = get_item_durability(user_id, pickaxe_name)
            if durability == -1 or durability > 0:
                return pickaxe_name
    return None

# ===============================
# ДАННЫЕ ДЛЯ ОХОТЫ
# ===============================

HUNTING_WEAPONS = {
    'Револьвер Marsel': {'price': 15000, 'class': 'Норма', 'target': ['маленькие'], 'desc': 'Надёжный револьвер для охоты на мелкую дичь', 'emoji': '🔫'},
    'Револьвер Magnum': {'price': 25000, 'class': 'Норма', 'target': ['средние'], 'desc': 'Мощный револьвер для охоты на среднюю дичь', 'emoji': '🔫'},
    'Ружьё Sobol Lemest': {'price': 45000, 'class': 'Прекрасно', 'target': ['маленькие', 'средние'], 'desc': 'Универсальное ружьё премиум-класса', 'emoji': '🔫'},
    'Винтовка Model Z': {'price': 55000, 'class': 'Прекрасно', 'target': ['маленькие', 'средние'], 'desc': 'Точная винтовка для профессионалов', 'emoji': '🎯'},
    'Винтовка Model X': {'price': 80000, 'class': 'Отлично', 'target': ['средние'], 'desc': 'Элитная винтовка для крупной дичи', 'emoji': '🎯'},
    'Винтовка Oul Spring': {'price': 120000, 'class': 'Великолепно', 'target': ['средние', 'высокие'], 'desc': 'Легендарная винтовка для настоящих охотников', 'emoji': '🏹'},
    'Винтовка Oul Small': {'price': 100000, 'class': 'Великолепно', 'target': ['маленькие'], 'desc': 'Специализированная винтовка для мелкой дичи', 'emoji': '🏹'},
    'Винтовка Sobol Rifle': {'price': 200000, 'class': 'Трофейно', 'target': ['маленькие', 'средние', 'высокие'], 'desc': 'Королевская винтовка для трофейной охоты', 'emoji': '👑'}
}

CAMOUFLAGE_TYPES = {
    'none': {'name': 'Без камуфляжа', 'bonus': 0, 'price': 0, 'emoji': '👤', 'desc': 'Обычная одежда, без маскировки'},
    'forest': {'name': '🌲 Лесной', 'bonus': 5, 'price': 5000, 'emoji': '🌲', 'desc': 'Идеально подходит для леса, повышает шанс на хороший трофей'},
    'snow': {'name': '❄️ Зимний', 'bonus': 5, 'price': 5000, 'emoji': '❄️', 'desc': 'Маскировка для снежной местности'},
    'desert': {'name': '🏜️ Пустынный', 'bonus': 5, 'price': 5000, 'emoji': '🏜️', 'desc': 'Отлично скрывает в пустынной местности'},
    'night': {'name': '🌙 Ночной', 'bonus': 8, 'price': 10000, 'emoji': '🌙', 'desc': 'Ночной камуфляж для охоты в темноте'},
    'elite': {'name': '⭐ Элитный', 'bonus': 12, 'price': 20000, 'emoji': '⭐', 'desc': 'Камуфляж высокого класса, заметно повышает шансы'},
    'legendary': {'name': '👑 Легендарный', 'bonus': 20, 'price': 50000, 'emoji': '👑', 'desc': 'Легендарный камуфляж, делающий вас невидимым'}
}

CLEANING_KITS = {
    'standard': {'name': '🧽 Стандартный', 'price': 3000, 'repair': 20, 'emoji': '🧽', 'desc': 'Обычный набор для чистки оружия'},
    'professional': {'name': '🔧 Профессиональный', 'price': 8000, 'repair': 50, 'emoji': '🔧', 'desc': 'Профессиональный набор, восстанавливает оружие'},
    'elite': {'name': '💎 Элитный', 'price': 20000, 'repair': 100, 'emoji': '💎', 'desc': 'Элитный набор, полностью восстанавливает оружие'}
}

ANIMALS = {
    'Заяц': {'tier': 1, 'class': 'маленькие', 'bronze': 50, 'silver': 100, 'gold': 200, 'diamond': 500, 'desc': 'Быстрый пугливый зверёк'},
    'Лиса': {'tier': 2, 'class': 'маленькие', 'bronze': 80, 'silver': 150, 'gold': 300, 'diamond': 800, 'desc': 'Хитрая рыжая красавица'},
    'Олень': {'tier': 3, 'class': 'средние', 'bronze': 150, 'silver': 300, 'gold': 600, 'diamond': 1500, 'desc': 'Благородный зверь, желанный трофей'},
    'Кабан': {'tier': 4, 'class': 'средние', 'bronze': 200, 'silver': 400, 'gold': 800, 'diamond': 2000, 'desc': 'Опасный противник, ценный трофей'},
    'Медведь': {'tier': 5, 'class': 'высокие', 'bronze': 400, 'silver': 800, 'gold': 1600, 'diamond': 4000, 'desc': 'Гроза лесов, легендарный трофей'},
    'Волк': {'tier': 6, 'class': 'высокие', 'bronze': 300, 'silver': 600, 'gold': 1200, 'diamond': 3000, 'desc': 'Хитрый хищник, ценный трофей'},
    'Лось': {'tier': 7, 'class': 'высокие', 'bronze': 500, 'silver': 1000, 'gold': 2000, 'diamond': 5000, 'desc': 'Король лесов, главный трофей охотника'},
}

WEAPON_QUALITY = {
    'poor': {'name': 'Плохое', 'multiplier': 0.7, 'break_chance': 15, 'emoji': '🔴', 'desc': 'Оружие плохого качества, быстро ломается'},
    'normal': {'name': 'Нормальное', 'multiplier': 1.0, 'break_chance': 3, 'emoji': '🟡', 'desc': 'Оружие среднего качества, надёжное'},
    'factory': {'name': 'С завода', 'multiplier': 1.3, 'break_chance': 1, 'emoji': '🟢', 'desc': 'Оружие высшего качества, почти вечное'}
}

def get_trophy_quality():
    roll = random.randint(1, 100)
    if roll <= 40: return 'bronze'
    elif roll <= 70: return 'silver'
    elif roll <= 90: return 'gold'
    else: return 'diamond'

def get_animal_for_weapon(weapon_name, camo_bonus):
    targets = HUNTING_WEAPONS[weapon_name]['target']
    available = [n for n, d in ANIMALS.items() if d['class'] in targets]
    if not available:
        available = list(ANIMALS.keys())
    weights = []
    for animal in available:
        tier = ANIMALS[animal]['tier']
        weight = 10 - tier + camo_bonus // 5
        weights.append(max(1, weight))
    return random.choices(available, weights=weights, k=1)[0]

def get_weapon_quality(user_id, weapon_name):
    cursor.execute('SELECT quality, durability FROM hunting_weapons WHERE user_id = ? AND weapon_name = ?', (user_id, weapon_name))
    res = cursor.fetchone()
    return res if res else ('normal', 100)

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

def get_user_hunting_weapon(user_id):
    cursor.execute('SELECT weapon_name, durability FROM hunting_weapons WHERE user_id = ? AND durability > 0 ORDER BY durability DESC', (user_id,))
    res = cursor.fetchone()
    return res[0] if res else None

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

# ===============================
# ФУНКЦИИ ДЛЯ СВАДЕБ
# ===============================

RING_TYPES = {
    'bronze': {'name': '🥉 Бронзовое', 'bonus': 1, 'price': 500, 'desc': 'Скромное кольцо для начала семейной жизни'},
    'silver': {'name': '🥈 Серебряное', 'bonus': 2, 'price': 1500, 'desc': 'Красивое серебряное кольцо для любимых'},
    'gold': {'name': '🥇 Золотое', 'bonus': 3, 'price': 5000, 'desc': 'Золотое кольцо для крепких отношений'},
    'platinum': {'name': '💎 Платиновое', 'bonus': 5, 'price': 15000, 'desc': 'Платиновое кольцо для настоящих душ'},
    'diamond': {'name': '💍 Бриллиантовое', 'bonus': 8, 'price': 50000, 'desc': 'Бриллиантовое кольцо для вечной любви'},
    'legendary': {'name': '👑 Легендарное', 'bonus': 15, 'price': 150000, 'desc': 'Легендарное кольцо, символ вечности'}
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
# БАЗОВЫЙ VIEW
# ===============================

class BaseView(View):
    def __init__(self, user_id, timeout=300):
        super().__init__(timeout=timeout)
        self.user_id = user_id
        self.message = None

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

# ===============================
# ОСТАЛЬНЫЕ VIEW КЛАССЫ
# ===============================

class TopView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=300)
        self.current_page = 0
        self.pages = [
            ("💰 Богатство", self.get_wealth_top),
            ("🎣 Рыбалка", self.get_fishing_top),
            ("⛏️ Шахта", self.get_mine_top),
            ("🏹 Охота", self.get_hunt_top),
            ("🎰 Казино", self.get_casino_top),
            ("💔 Разводы", self.get_divorce_top)
        ]

    def get_wealth_top(self):
        cursor.execute("SELECT user_id, balance FROM users ORDER BY balance DESC LIMIT 10")
        return cursor.fetchall(), "💰 БОГАТСТВО", "монет"

    def get_fishing_top(self):
        cursor.execute("SELECT user_id, total_caught, best_fish FROM fishing_cooldowns ORDER BY total_caught DESC LIMIT 10")
        return cursor.fetchall(), "🎣 РЫБАЛКА", "рыб"

    def get_mine_top(self):
        cursor.execute("SELECT user_id, total_mined, best_ore FROM mine_cooldowns ORDER BY total_mined DESC LIMIT 10")
        return cursor.fetchall(), "⛏️ ШАХТА", "руд"

    def get_hunt_top(self):
        cursor.execute("SELECT user_id, total_hunts, best_trophy FROM hunting_cooldowns ORDER BY total_hunts DESC LIMIT 10")
        return cursor.fetchall(), "🏹 ОХОТА", "охот"

    def get_casino_top(self):
        cursor.execute("SELECT user_id, total_won, biggest_win FROM casino_stats ORDER BY total_won DESC LIMIT 10")
        return cursor.fetchall(), "🎰 КАЗИНО", "выиграно"

    def get_divorce_top(self):
        cursor.execute("SELECT user_id, divorces FROM divorce_stats ORDER BY divorces DESC LIMIT 10")
        return cursor.fetchall(), "💔 РАЗВОДЫ", "разводов"

    async def show_page(self, interaction, page_num):
        if page_num < 0 or page_num >= len(self.pages):
            return
        
        name, func = self.pages[page_num]
        data, title, unit = func()
        
        embed = discord.Embed(title=f"🏆 {title}", color=discord.Color.gold())
        if not data:
            embed.description = "📭 Нет данных!"
        else:
            desc = ""
            for i, row in enumerate(data, 1):
                try:
                    user = await bot.fetch_user(row[0])
                    name_display = user.name
                except:
                    name_display = f"ID: {row[0]}"
                
                if len(row) >= 3:
                    desc += f"#{i} **{name_display}** — {row[1]} {unit}"
                    if row[2]:
                        desc += f" (лучшее: {row[2]})"
                    desc += "\n"
                else:
                    desc += f"#{i} **{name_display}** — {row[1]} {unit}\n"
            embed.description = desc
        
        embed.set_footer(text=f"Страница {page_num + 1}/{len(self.pages)}")
        
        self.clear_items()
        
        if page_num > 0:
            prev = Button(label='◀️ Назад', style=discord.ButtonStyle.secondary, custom_id='top_prev')
            prev.callback = self.prev_page
            self.add_item(prev)
        
        if page_num < len(self.pages) - 1:
            next_btn = Button(label='Вперед ▶️', style=discord.ButtonStyle.secondary, custom_id='top_next')
            next_btn.callback = self.next_page
            self.add_item(next_btn)
        
        back = Button(label='🔙 В меню', style=discord.ButtonStyle.red, custom_id='top_back')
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
        await interaction.response.edit_message(content='🏠 **ГЛАВНОЕ МЕНЮ**', view=MainMenuView(self.user_id))

    @discord.ui.button(label='🏆 Топы', style=discord.ButtonStyle.blurple)
    async def show_top(self, interaction, button):
        await self.show_page(interaction, 0)

class FishingView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=300)

    @discord.ui.button(label='🎣 Ловить рыбу', style=discord.ButtonStyle.green)
    async def fish_button(self, interaction, button):
        user_id = self.user_id
        cursor.execute('SELECT last_fish FROM fishing_cooldowns WHERE user_id = ?', (user_id,))
        res = cursor.fetchone()
        now = int(time.time())
        
        if res and now - res[0] < 20:
            rem = 20 - (now - res[0])
            await interaction.response.edit_message(content=f'⏳ Подожди ещё **{rem} сек**', view=self)
            return
        
        rod = get_user_rod(user_id)
        if not rod:
            await interaction.response.edit_message(content='❌ Купи удочку в магазине!', view=self)
            return
        
        if get_item_durability(user_id, rod) == 0:
            await interaction.response.edit_message(content=f'❌ **{rod}** сломалась!', view=self)
            return
        
        reduce_durability(user_id, rod, 1)
        fish = get_fish_with_rod(rod)
        add_item_to_inventory(user_id, fish['name'], 1)
        update_fishing_stat(user_id, fish['name'])
        cursor.execute('UPDATE fishing_cooldowns SET last_fish = ? WHERE user_id = ?', (now, user_id))
        conn.commit()
        
        rarity_emojis = {'Мусор': '🗑️', 'Обычная': '🐟', 'Необычная': '🐠', 'Редкая': '🐡', 'Супер-редкая': '🐋', 'Эпическая': '🐉', 'Мифическая': '🌟', 'Легендарная': '💫', 'Трофейная': '🏆'}
        
        embed = discord.Embed(
            title='🎣 РЕЗУЛЬТАТ РЫБАЛКИ',
            description=f'{rarity_emojis.get(fish["rarity"], "🐟")} Ты поймал **{fish["name"]}**!',
            color=discord.Color.blue()
        )
        embed.add_field(name='📊 Редкость', value=fish["rarity"], inline=True)
        embed.add_field(name='💰 Цена', value=f'{fish["value"]} монет', inline=True)
        embed.add_field(name='📝 Описание', value=fish.get('desc', 'Нет описания'), inline=False)
        embed.set_footer(text='⏳ Следующая рыбалка через 20 секунд')
        
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label='🏪 Магазин рыб', style=discord.ButtonStyle.blurple)
    async def fish_shop_button(self, interaction, button):
        await interaction.response.edit_message(content='🐟 **МАГАЗИН РЫБ**', view=FishShopView(self.user_id))

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.red)
    async def back_button(self, interaction, button):
        await interaction.response.edit_message(content='🏠 **ГЛАВНОЕ МЕНЮ**', view=MainMenuView(self.user_id))

class FishShopView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=300)
        self.update_view()

    def update_view(self):
        self.clear_items()
        embed = discord.Embed(title='🐟 **МАГАЗИН РЫБ**', color=discord.Color.blue())
        desc = "**🎣 УДОЧКИ**\n"
        for name, data in ROD_RARITIES.items():
            dur = ROD_DURABILITY[name]
            desc += f'• **{name}** — {data["price"]} монет\n'
            desc += f'  📝 {data["desc"]}\n'
            desc += f'  🔧 Прочность: {"∞" if dur == float("inf") else dur}\n\n'
        
        desc += "\n**🐟 ТВОЯ РЫБА**\n"
        inv = get_inventory(self.user_id)
        fish_items = [(n, q) for n, q, _ in inv if any(f['name'] == n for f in FISH)]
        if fish_items:
            for name, qty in fish_items:
                fd = next((f for f in FISH if f['name'] == name), None)
                if fd:
                    desc += f'• **{name}** — {qty} шт. (цена: {fd["value"]} монет)\n'
                    desc += f'  📝 {fd.get("desc", "Нет описания")}\n\n'
        else:
            desc += 'У тебя нет рыбы! 🎣\n'
        
        embed.description = desc
        
        for name, data in ROD_RARITIES.items():
            btn = Button(label=f'🎣 {name} ({data["price"]}₽)', style=discord.ButtonStyle.secondary, custom_id=f'fish_rod_{name}')
            btn.callback = self.buy_rod
            self.add_item(btn)
        
        for name, qty in fish_items:
            fd = next((f for f in FISH if f['name'] == name), None)
            if fd:
                btn = Button(label=f'🐟 {name} ({qty} шт.)', style=discord.ButtonStyle.secondary, custom_id=f'fish_sell_{name}')
                btn.callback = self.sell_fish
                self.add_item(btn)
        
        if fish_items:
            sell_all = Button(label='📦 Продать всю рыбу', style=discord.ButtonStyle.green, custom_id='sell_all_fish')
            sell_all.callback = self.sell_all_fish
            self.add_item(sell_all)
        
        back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id='back')
        back.callback = self.back_callback
        self.add_item(back)
        self.message = embed

    async def buy_rod(self, interaction):
        name = interaction.data['custom_id'].replace('fish_rod_', '')
        price = ROD_RARITIES[name]['price']
        bal = get_balance(self.user_id)
        if bal < price:
            embed = discord.Embed(title='❌ Ошибка', description=f'Нужно **{price}** монет, у тебя **{bal}**', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        set_balance(self.user_id, bal - price)
        dur = ROD_DURABILITY[name]
        add_item_to_inventory(self.user_id, name, 1, dur if dur != float('inf') else -1)
        embed = discord.Embed(title='✅ Куплено!', description=f'Ты купил **{name}** за **{price}** монет!', color=discord.Color.green())
        await interaction.response.edit_message(embed=embed, view=self)
        self.update_view()

    async def sell_fish(self, interaction):
        name = interaction.data['custom_id'].replace('fish_sell_', '')
        fd = next((f for f in FISH if f['name'] == name), None)
        if not fd:
            return
        if not remove_item_from_inventory(self.user_id, name, 1):
            await interaction.response.send_message('❌ Нет рыбы!', ephemeral=True)
            return
        set_balance(self.user_id, get_balance(self.user_id) + fd['value'])
        embed = discord.Embed(title='💰 Продано!', description=f'**{name}** продана за **{fd["value"]}** монет!', color=discord.Color.gold())
        await interaction.response.edit_message(embed=embed, view=self)
        self.update_view()

    async def sell_all_fish(self, interaction):
        inv = get_inventory(self.user_id)
        total = 0
        sold = []
        for name, qty, _ in inv:
            fd = next((f for f in FISH if f['name'] == name), None)
            if fd:
                if remove_item_from_inventory(self.user_id, name, qty):
                    total += fd['value'] * qty
                    sold.append(f'{name} x{qty}')
        if total > 0:
            set_balance(self.user_id, get_balance(self.user_id) + total)
            embed = discord.Embed(title='💰 Продано!', description='\n'.join(sold) + f'\n\nВсего: **{total}** монет!', color=discord.Color.gold())
            await interaction.response.edit_message(embed=embed, view=self)
            self.update_view()
        else:
            await interaction.response.send_message('❌ Нет рыбы для продажи!', ephemeral=True)

    async def back_callback(self, interaction):
        await interaction.response.edit_message(content='🎣 **РЫБАЛКА**', view=FishingView(self.user_id))

class MineView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=300)

    @discord.ui.button(label='⛏️ Копать', style=discord.ButtonStyle.green)
    async def mine_button(self, interaction, button):
        user_id = self.user_id
        cursor.execute('SELECT last_mine FROM mine_cooldowns WHERE user_id = ?', (user_id,))
        res = cursor.fetchone()
        now = int(time.time())
        
        if res and now - res[0] < 60:
            rem = 60 - (now - res[0])
            await interaction.response.edit_message(content=f'⏳ Подожди ещё **{rem} сек**', view=self)
            return
        
        pickaxe = get_user_pickaxe(user_id)
        if not pickaxe:
            await interaction.response.edit_message(content='❌ Купи кирку в магазине руд!', view=self)
            return
        
        if get_item_durability(user_id, pickaxe) == 0:
            await interaction.response.edit_message(content=f'❌ **{pickaxe}** сломалась!', view=self)
            return
        
        reduce_durability(user_id, pickaxe, 1)
        count = random.randint(1, 5)
        ores = []
        for _ in range(count):
            ore = get_ore_with_pickaxe(pickaxe)
            ores.append(ore)
            add_item_to_inventory(user_id, ore['name'], 1)
            update_mine_stat(user_id, ore['name'])
        
        cursor.execute('UPDATE mine_cooldowns SET last_mine = ? WHERE user_id = ?', (now, user_id))
        conn.commit()
        
        rarity_emojis = {'Мусор': '🗑️', 'Обычная': '🪨', 'Необычная': '💎', 'Редкая': '🔮', 'Супер-редкая': '💠', 'Эпическая': '⚡', 'Мифическая': '🌟', 'Легендарная': '💫', 'Трофейная': '🏆'}
        
        embed = discord.Embed(title='⛏️ РЕЗУЛЬТАТ ДОБЫЧИ', color=discord.Color.gold())
        desc = ""
        for ore in ores:
            desc += f"{rarity_emojis.get(ore['rarity'], '🪨')} **{ore['name']}** ({ore['rarity']})\n"
            desc += f"  📝 {ore.get('desc', 'Нет описания')}\n"
            desc += f"  💰 {ore['value']} монет\n\n"
        
        embed.description = desc
        total = sum(o['value'] for o in ores)
        embed.add_field(name='💰 Общая ценность', value=f'{total} монет', inline=True)
        embed.add_field(name='📦 Всего предметов', value=f'{len(ores)} шт.', inline=True)
        embed.set_footer(text='⏳ Следующая добыча через 1 минуту')
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label='💎 Магазин руд', style=discord.ButtonStyle.blurple)
    async def ore_shop_button(self, interaction, button):
        await interaction.response.edit_message(content='💎 **МАГАЗИН РУД**', view=OreShopView(self.user_id))

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.red)
    async def back_button(self, interaction, button):
        await interaction.response.edit_message(content='🏠 **ГЛАВНОЕ МЕНЮ**', view=MainMenuView(self.user_id))

class OreShopView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=300)
        self.update_view()

    def update_view(self):
        self.clear_items()
        embed = discord.Embed(title='💎 **МАГАЗИН РУД**', color=discord.Color.blue())
        desc = "**⛏️ КИРКИ**\n"
        for name, data in PICKAXE_RARITIES.items():
            dur = PICKAXE_DURABILITY[name]
            desc += f'• **{name}** — {data["price"]} монет\n'
            desc += f'  📝 {data["desc"]}\n'
            desc += f'  🔧 Прочность: {"∞" if dur == float("inf") else dur}\n\n'
        
        desc += "\n**💎 ТВОИ РУДЫ**\n"
        inv = get_inventory(self.user_id)
        ore_items = [(n, q) for n, q, _ in inv if any(o['name'] == n for o in ORES)]
        if ore_items:
            for name, qty in ore_items:
                od = next((o for o in ORES if o['name'] == name), None)
                if od:
                    desc += f'• **{name}** — {qty} шт. (цена: {od["value"]} монет)\n'
                    desc += f'  📝 {od.get("desc", "Нет описания")}\n\n'
        else:
            desc += 'У тебя нет руд! ⛏️\n'
        
        embed.description = desc
        
        for name, data in PICKAXE_RARITIES.items():
            btn = Button(label=f'⛏️ {name} ({data["price"]}₽)', style=discord.ButtonStyle.secondary, custom_id=f'ore_pick_{name}')
            btn.callback = self.buy_pickaxe
            self.add_item(btn)
        
        for name, qty in ore_items:
            od = next((o for o in ORES if o['name'] == name), None)
            if od:
                btn = Button(label=f'💎 {name} ({qty} шт.)', style=discord.ButtonStyle.secondary, custom_id=f'ore_sell_{name}')
                btn.callback = self.sell_ore
                self.add_item(btn)
        
        if ore_items:
            sell_all = Button(label='📦 Продать все руды', style=discord.ButtonStyle.green, custom_id='sell_all_ores')
            sell_all.callback = self.sell_all_ores
            self.add_item(sell_all)
        
        back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id='back')
        back.callback = self.back_callback
        self.add_item(back)
        self.message = embed

    async def buy_pickaxe(self, interaction):
        name = interaction.data['custom_id'].replace('ore_pick_', '')
        price = PICKAXE_RARITIES[name]['price']
        bal = get_balance(self.user_id)
        if bal < price:
            embed = discord.Embed(title='❌ Ошибка', description=f'Нужно **{price}** монет, у тебя **{bal}**', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        set_balance(self.user_id, bal - price)
        dur = PICKAXE_DURABILITY[name]
        add_item_to_inventory(self.user_id, name, 1, dur if dur != float('inf') else -1)
        embed = discord.Embed(title='✅ Куплено!', description=f'Ты купил **{name}** за **{price}** монет!', color=discord.Color.green())
        await interaction.response.edit_message(embed=embed, view=self)
        self.update_view()

    async def sell_ore(self, interaction):
        name = interaction.data['custom_id'].replace('ore_sell_', '')
        od = next((o for o in ORES if o['name'] == name), None)
        if not od:
            return
        if not remove_item_from_inventory(self.user_id, name, 1):
            await interaction.response.send_message('❌ Нет руды!', ephemeral=True)
            return
        set_balance(self.user_id, get_balance(self.user_id) + od['value'])
        embed = discord.Embed(title='💰 Продано!', description=f'**{name}** продана за **{od["value"]}** монет!', color=discord.Color.gold())
        await interaction.response.edit_message(embed=embed, view=self)
        self.update_view()

    async def sell_all_ores(self, interaction):
        inv = get_inventory(self.user_id)
        total = 0
        sold = []
        for name, qty, _ in inv:
            od = next((o for o in ORES if o['name'] == name), None)
            if od:
                if remove_item_from_inventory(self.user_id, name, qty):
                    total += od['value'] * qty
                    sold.append(f'{name} x{qty}')
        if total > 0:
            set_balance(self.user_id, get_balance(self.user_id) + total)
            embed = discord.Embed(title='💰 Продано!', description='\n'.join(sold) + f'\n\nВсего: **{total}** монет!', color=discord.Color.gold())
            await interaction.response.edit_message(embed=embed, view=self)
            self.update_view()
        else:
            await interaction.response.send_message('❌ Нет руд для продажи!', ephemeral=True)

    async def back_callback(self, interaction):
        await interaction.response.edit_message(content='⛏️ **ШАХТА**', view=MineView(self.user_id))

class HuntingMainView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=300)

    @discord.ui.button(label='🏹 Пойти на охоту', style=discord.ButtonStyle.green)
    async def hunt_button(self, interaction, button):
        user_id = self.user_id
        cursor.execute('SELECT last_hunt FROM hunting_cooldowns WHERE user_id = ?', (user_id,))
        res = cursor.fetchone()
        now = int(time.time())
        
        if res and now - res[0] < 900:
            rem = 900 - (now - res[0])
            m, s = rem // 60, rem % 60
            await interaction.response.edit_message(content=f'⏳ Подожди ещё **{m} мин {s} сек**', view=self)
            return
        
        weapon = get_user_hunting_weapon(user_id)
        if not weapon:
            await interaction.response.edit_message(content='❌ Купи оружие в магазине охоты!', view=self)
            return
        
        quality, durability = get_weapon_quality(user_id, weapon)
        if quality == 'poor' and durability <= 0:
            await interaction.response.edit_message(content=f'❌ **{weapon}** сломалось!', view=self)
            return
        
        camo_type, camo_bonus = get_camouflage(user_id)
        animal = get_animal_for_weapon(weapon, camo_bonus)
        trophy = get_trophy_quality()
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
        update_hunt_stat(user_id, trophy)
        cursor.execute('UPDATE hunting_cooldowns SET last_hunt = ? WHERE user_id = ?', (now, user_id))
        conn.commit()
        
        trophy_emojis = {'bronze': '🥉', 'silver': '🥈', 'gold': '🥇', 'diamond': '💎'}
        quality_emojis = {'poor': '🔴', 'normal': '🟡', 'factory': '🟢'}
        
        embed = discord.Embed(
            title='🏹 РЕЗУЛЬТАТ ОХОТЫ',
            color=discord.Color.gold()
        )
        desc = f'🔫 **{weapon}** {quality_emojis[quality]} {WEAPON_QUALITY[quality]["name"]}\n'
        desc += f'🎯 Цель: **{animal}** — {ANIMALS[animal]["desc"]}\n'
        desc += f'🏆 Трофей: {trophy_emojis[trophy]} **{trophy.capitalize()}**\n'
        desc += f'💰 Ценность: **{final_value}** монет'
        embed.description = desc
        
        if camo_type != 'none':
            embed.add_field(name='🎨 Камуфляж', value=f'{CAMOUFLAGE_TYPES[camo_type]["name"]} (+{camo_bonus}%)', inline=True)
        embed.add_field(name='🔧 Прочность', value=f'{new_durability}%', inline=True)
        embed.set_footer(text='⏳ Следующая охота через 15 минут')
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label='🏪 Магазин охоты', style=discord.ButtonStyle.blurple)
    async def shop_button(self, interaction, button):
        await interaction.response.edit_message(content='🏪 **МАГАЗИН ОХОТЫ**', view=HuntingShopView(self.user_id))

    @discord.ui.button(label='🔧 Снаряжение', style=discord.ButtonStyle.gray)
    async def equipment_button(self, interaction, button):
        embed = discord.Embed(title='🔧 **СНАРЯЖЕНИЕ**', color=discord.Color.blue())
        
        cursor.execute('SELECT weapon_name, quality, durability FROM hunting_weapons WHERE user_id = ?', (self.user_id,))
        weapons = cursor.fetchall()
        if weapons:
            txt = ""
            for name, quality, dur in weapons:
                q = WEAPON_QUALITY[quality]
                txt += f'🔫 **{name}**\n'
                txt += f'  {q["emoji"]} {q["name"]} — {q["desc"]}\n'
                txt += f'  🔧 Прочность: {dur}%\n\n'
            embed.add_field(name='🔫 Оружие', value=txt, inline=False)
        else:
            embed.add_field(name='🔫 Оружие', value='❌ Нет оружия', inline=False)
        
        camo_type, bonus = get_camouflage(self.user_id)
        camo_data = CAMOUFLAGE_TYPES[camo_type]
        embed.add_field(name='🎨 Камуфляж', value=f'{camo_data["emoji"]} {camo_data["name"]} (+{bonus}%)\n{camo_data["desc"]}', inline=True)
        
        # Добавляем кнопку назад
        back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id='back_equip')
        back.callback = self.back_equip_callback
        self.add_item(back)
        await interaction.response.edit_message(embed=embed, view=self)

    async def back_equip_callback(self, interaction):
        await interaction.response.edit_message(content='🏹 **ОХОТА**', view=HuntingMainView(self.user_id))

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.red)
    async def back_callback(self, interaction, button):
        await interaction.response.edit_message(content='🏠 **ГЛАВНОЕ МЕНЮ**', view=MainMenuView(self.user_id))

class HuntingShopView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=300)
        self.update_view()

    def update_view(self):
        self.clear_items()
        embed = discord.Embed(title='🏪 **МАГАЗИН ОХОТЫ**', color=discord.Color.green())
        
        desc = "**🔫 ОРУЖИЕ**\n"
        for name, data in HUNTING_WEAPONS.items():
            desc += f'• **{name}** — {data["price"]} монет\n'
            desc += f'  📊 Класс: {data["class"]}\n'
            desc += f'  📝 {data["desc"]}\n'
            desc += f'  🎯 Цель: {", ".join(data["target"])}\n\n'
        
        desc += "**🎨 КАМУФЛЯЖИ**\n"
        for key, data in CAMOUFLAGE_TYPES.items():
            if key != 'none':
                desc += f'• {data["emoji"]} {data["name"]} — {data["price"]} монет\n'
                desc += f'  📝 {data["desc"]}\n'
                desc += f'  📊 Бонус: +{data["bonus"]}%\n\n'
        
        desc += "**🔧 КОМПЛЕКТЫ ДЛЯ ЧИСТКИ**\n"
        for key, data in CLEANING_KITS.items():
            desc += f'• {data["emoji"]} {data["name"]} — {data["price"]} монет\n'
            desc += f'  📝 {data["desc"]}\n'
            desc += f'  📊 Восстанавливает: {data["repair"]}% прочности\n\n'
        
        embed.description = desc
        embed.set_footer(text='Нажми на кнопку для покупки')
        
        # Кнопки оружия
        for name in HUNTING_WEAPONS:
            btn = Button(label=f'{HUNTING_WEAPONS[name]["emoji"]} {name}', style=discord.ButtonStyle.secondary, custom_id=f'hunt_weapon_{name}')
            btn.callback = self.buy_weapon
            self.add_item(btn)
        
        # Кнопки камуфляжей
        for key in CAMOUFLAGE_TYPES:
            if key != 'none':
                btn = Button(label=f'{CAMOUFLAGE_TYPES[key]["emoji"]} {key.capitalize()}', style=discord.ButtonStyle.secondary, custom_id=f'hunt_camo_{key}')
                btn.callback = self.buy_camo
                self.add_item(btn)
        
        # Кнопки комплектов
        for key in CLEANING_KITS:
            btn = Button(label=f'{CLEANING_KITS[key]["emoji"]} {key.capitalize()}', style=discord.ButtonStyle.secondary, custom_id=f'hunt_clean_{key}')
            btn.callback = self.buy_clean
            self.add_item(btn)
        
        back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id='back')
        back.callback = self.back_callback
        self.add_item(back)
        self.message = embed

    async def buy_weapon(self, interaction):
        name = interaction.data['custom_id'].replace('hunt_weapon_', '')
        price = HUNTING_WEAPONS[name]['price']
        bal = get_balance(self.user_id)
        if bal < price:
            embed = discord.Embed(title='❌ Ошибка', description=f'Нужно **{price}** монет, у тебя **{bal}**', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        
        cursor.execute('SELECT quality FROM hunting_weapons WHERE user_id = ? AND weapon_name = ?', (self.user_id, name))
        if cursor.fetchone():
            embed = discord.Embed(title='⚠️ Уже есть', description=f'У тебя уже есть **{name}**!', color=discord.Color.orange())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        
        set_balance(self.user_id, bal - price)
        update_weapon_quality(self.user_id, name, 'normal', 100)
        embed = discord.Embed(title='✅ Куплено!', description=f'Ты купил **{name}** за **{price}** монет!', color=discord.Color.green())
        await interaction.response.edit_message(embed=embed, view=self)
        self.update_view()

    async def buy_camo(self, interaction):
        key = interaction.data['custom_id'].replace('hunt_camo_', '')
        price = CAMOUFLAGE_TYPES[key]['price']
        bal = get_balance(self.user_id)
        if bal < price:
            embed = discord.Embed(title='❌ Ошибка', description=f'Нужно **{price}** монет, у тебя **{bal}**', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        set_balance(self.user_id, bal - price)
        update_camouflage(self.user_id, key)
        embed = discord.Embed(title='✅ Куплено!', description=f'Ты купил **{CAMOUFLAGE_TYPES[key]["name"]}** за **{price}** монет!', color=discord.Color.green())
        await interaction.response.edit_message(embed=embed, view=self)
        self.update_view()

    async def buy_clean(self, interaction):
        key = interaction.data['custom_id'].replace('hunt_clean_', '')
        price = CLEANING_KITS[key]['price']
        bal = get_balance(self.user_id)
        if bal < price:
            embed = discord.Embed(title='❌ Ошибка', description=f'Нужно **{price}** монет, у тебя **{bal}**', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        
        cursor.execute('SELECT weapon_name, quality, durability FROM hunting_weapons WHERE user_id = ?', (self.user_id,))
        weapons = cursor.fetchall()
        if not weapons:
            embed = discord.Embed(title='❌ Ошибка', description='У тебя нет оружия для чистки!', color=discord.Color.red())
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
        
        embed = discord.Embed(title='✅ Оружие очищено!', description=f'Восстановлено на {repair}%', color=discord.Color.green())
        if improved:
            embed.add_field(name='✨ Улучшения', value='\n'.join(improved), inline=False)
        await interaction.response.edit_message(embed=embed, view=self)
        self.update_view()

    async def back_callback(self, interaction):
        await interaction.response.edit_message(content='🏹 **ОХОТА**', view=HuntingMainView(self.user_id))

class FactoryView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=300)

    @discord.ui.button(label='🏭 Работать', style=discord.ButtonStyle.green)
    async def work_button(self, interaction, button):
        user_id = self.user_id
        cursor.execute('SELECT last_claim FROM cooldowns WHERE user_id = ?', (user_id,))
        res = cursor.fetchone()
        now = int(time.time())
        
        if res and now - res[0] < 30:
            rem = 30 - (now - res[0])
            await interaction.response.edit_message(content=f'⏳ Подожди ещё **{rem} сек**', view=self)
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

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.red)
    async def back_button(self, interaction, button):
        await interaction.response.edit_message(content='🏠 **ГЛАВНОЕ МЕНЮ**', view=MainMenuView(self.user_id))

class ShopView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=300)
        self.update_view()

    def update_view(self):
        self.clear_items()
        cursor.execute('SELECT item_name, price, description FROM shop ORDER BY price')
        items = cursor.fetchall()
        
        embed = discord.Embed(title='🛒 **МАГАЗИН**', color=discord.Color.blue())
        if not items:
            embed.description = '📭 Магазин пуст! Админ может добавить товары через `!создать_предмет`'
        else:
            desc = ""
            for name, price, desc_text in items:
                desc += f'• **{name}** — {price} монет\n'
                if desc_text:
                    desc += f'  📝 {desc_text}\n\n'
                else:
                    desc += '\n'
            embed.description = desc
        
        for name, price, desc_text in items:
            btn = Button(label=f'{name} ({price}₽)', style=discord.ButtonStyle.secondary, custom_id=f'shop_{name}')
            btn.callback = self.buy_item
            self.add_item(btn)
        
        back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id='back')
        back.callback = self.back_callback
        self.add_item(back)
        self.message = embed

    async def buy_item(self, interaction):
        name = interaction.data['custom_id'].replace('shop_', '')
        cursor.execute('SELECT price, description FROM shop WHERE item_name = ?', (name,))
        res = cursor.fetchone()
        if not res:
            return
        price, desc = res
        bal = get_balance(self.user_id)
        if bal < price:
            embed = discord.Embed(title='❌ Ошибка', description=f'Нужно **{price}** монет, у тебя **{bal}**', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        set_balance(self.user_id, bal - price)
        add_item_to_inventory(self.user_id, name, 1)
        embed = discord.Embed(title='✅ Куплено!', description=f'Ты купил **{name}** за **{price}** монет!', color=discord.Color.green())
        await interaction.response.edit_message(embed=embed, view=self)
        self.update_view()

    async def back_callback(self, interaction):
        await interaction.response.edit_message(content='🏠 **ГЛАВНОЕ МЕНЮ**', view=MainMenuView(self.user_id))

class InventoryView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=300)
        self.update_view()

    def update_view(self):
        self.clear_items()
        inv = get_inventory(self.user_id)
        
        embed = discord.Embed(title='🎒 **ИНВЕНТАРЬ**', color=discord.Color.blue())
        if not inv:
            embed.description = '📭 У тебя пустой инвентарь.'
        else:
            desc = ""
            for name, qty, dur in inv:
                desc += f'• **{name}** — {qty} шт.'
                if any(rod in name for rod in ROD_RARITIES) and dur != -1:
                    desc += f' (🔧{dur})'
                elif any(pick in name for pick in PICKAXE_RARITIES) and dur != -1:
                    desc += f' (🔧{dur})'
                desc += '\n'
            embed.description = desc
        
        for name, qty, dur in inv:
            btn = Button(label=f'{name} ({qty} шт.)', style=discord.ButtonStyle.secondary, custom_id=f'inv_{name}')
            btn.callback = self.item_action
            self.add_item(btn)
        
        back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id='back')
        back.callback = self.back_callback
        self.add_item(back)
        self.message = embed

    async def item_action(self, interaction):
        name = interaction.data['custom_id'].replace('inv_', '')
        cursor.execute('SELECT quantity, durability FROM inventory WHERE user_id = ? AND item_name = ?', (self.user_id, name))
        res = cursor.fetchone()
        if not res:
            return
        qty, dur = res
        
        embed = discord.Embed(title=f'🎒 {name}', color=discord.Color.blue())
        embed.add_field(name='📦 Количество', value=f'{qty} шт.', inline=True)
        if dur != -1:
            embed.add_field(name='🔧 Прочность', value=f'{dur} использований', inline=True)
        
        # Ищем описание
        desc = None
        for fish in FISH:
            if fish['name'] == name:
                desc = fish.get('desc', 'Рыба')
                break
        for ore in ORES:
            if ore['name'] == name:
                desc = ore.get('desc', 'Руда')
                break
        for rod in ROD_RARITIES:
            if rod == name:
                desc = ROD_RARITIES[rod].get('desc', 'Удочка')
                break
        for pick in PICKAXE_RARITIES:
            if pick == name:
                desc = PICKAXE_RARITIES[pick].get('desc', 'Кирка')
                break
        
        if desc:
            embed.add_field(name='📝 Описание', value=desc, inline=False)
        
        price = None
        fish_data = next((f for f in FISH if f['name'] == name), None)
        if fish_data:
            price = fish_data['value']
        else:
            ore_data = next((o for o in ORES if o['name'] == name), None)
            if ore_data:
                price = ore_data['value']
            else:
                cursor.execute('SELECT price FROM shop WHERE item_name = ?', (name,))
                shop_res = cursor.fetchone()
                if shop_res:
                    price = shop_res[0] // 2
        
        if price:
            embed.add_field(name='💰 Цена продажи', value=f'{price} монет', inline=True)
        
        view = ItemActionView(self.user_id, name, qty, price, self)
        await interaction.response.edit_message(embed=embed, view=view)

    async def back_callback(self, interaction):
        await interaction.response.edit_message(content='🏠 **ГЛАВНОЕ МЕНЮ**', view=MainMenuView(self.user_id))

class ItemActionView(BaseView):
    def __init__(self, user_id, item_name, quantity, price, parent_view):
        super().__init__(user_id, timeout=300)
        self.item_name = item_name
        self.quantity = quantity
        self.price = price
        self.parent_view = parent_view

    @discord.ui.button(label='💰 Продать', style=discord.ButtonStyle.green)
    async def sell_button(self, interaction, button):
        if not self.price:
            embed = discord.Embed(title='❌ Ошибка', description='Этот предмет нельзя продать!', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        if not remove_item_from_inventory(self.user_id, self.item_name, 1):
            embed = discord.Embed(title='❌ Ошибка', description='У тебя нет этого предмета!', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        set_balance(self.user_id, get_balance(self.user_id) + self.price)
        embed = discord.Embed(title='💰 Продано!', description=f'Продано **{self.item_name}** за **{self.price}** монет!', color=discord.Color.gold())
        await interaction.response.edit_message(embed=embed, view=self)
        self.parent_view.update_view()

    @discord.ui.button(label='🗑️ Удалить', style=discord.ButtonStyle.red)
    async def delete_button(self, interaction, button):
        if remove_item_from_inventory(self.user_id, self.item_name, 1):
            embed = discord.Embed(title='🗑️ Удалено!', description=f'**{self.item_name}** удалён из инвентаря.', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
        else:
            embed = discord.Embed(title='❌ Ошибка', description='Не удалось удалить предмет.', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
        self.parent_view.update_view()

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.gray)
    async def back_button(self, interaction, button):
        await interaction.response.edit_message(embed=self.parent_view.message, view=self.parent_view)

class TransferView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=300)

    @discord.ui.button(label='💸 Передать монеты', style=discord.ButtonStyle.green)
    async def transfer_button(self, interaction, button):
        await interaction.response.edit_message(content='💸 Напиши в чат: `!передать @пользователь 100`', view=self)

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.red)
    async def back_button(self, interaction, button):
        await interaction.response.edit_message(content='🏠 **ГЛАВНОЕ МЕНЮ**', view=MainMenuView(self.user_id))

class CraftingView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=300)
        self.update_view()

    def update_view(self):
        self.clear_items()
        recipes = get_all_recipes()
        
        embed = discord.Embed(title='🔨 **КРАФТИНГ**', color=discord.Color.orange())
        if not recipes:
            embed.description = '📭 Рецептов пока нет! Админ может добавить их через `!создать_крафт`'
        else:
            for recipe in recipes:
                ingredients = []
                for i in range(3, 11, 2):
                    if recipe[i] and recipe[i+1] > 0:
                        ingredients.append(f"{recipe[i]} x{recipe[i+1]}")
                desc = f"📦 Результат: {recipe[1]} x{recipe[2]}\n📋 Ингредиенты: {', '.join(ingredients)}"
                if recipe[11]:
                    desc += f"\n📝 {recipe[11]}"
                embed.add_field(name=f"#{recipe[0]}", value=desc, inline=False)
            
            for recipe in recipes:
                btn = Button(label=f"#{recipe[0]} → {recipe[1]}", style=discord.ButtonStyle.secondary, custom_id=f'craft_{recipe[0]}')
                btn.callback = self.craft_callback
                self.add_item(btn)
        
        back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id='back')
        back.callback = self.back_callback
        self.add_item(back)
        self.message = embed

    async def craft_callback(self, interaction):
        recipe_id = int(interaction.data['custom_id'].replace('craft_', ''))
        success, msg = craft_item(self.user_id, recipe_id)
        embed = discord.Embed(title='🔨 КРАФТИНГ', description=msg, color=discord.Color.green() if success else discord.Color.red())
        await interaction.response.edit_message(embed=embed, view=self)
        self.update_view()

    async def back_callback(self, interaction):
        await interaction.response.edit_message(content='🏠 **ГЛАВНОЕ МЕНЮ**', view=MainMenuView(self.user_id))

class MarriageMainView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=300)

    @discord.ui.button(label='💍 Состояние брака', style=discord.ButtonStyle.green)
    async def status_button(self, interaction, button):
        if not is_married(self.user_id):
            embed = discord.Embed(title='💔 **Вы не состоите в браке**', description='Найди свою вторую половинку! 💕', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        
        marriage = get_marriage(self.user_id)
        partner = get_partner(self.user_id)
        love = get_love_points(self.user_id)
        duration = get_marriage_duration(self.user_id)
        days = duration // 86400
        hours = (duration % 86400) // 3600
        
        try:
            pu = await bot.fetch_user(partner)
            pname = pu.name
        except:
            pname = f'ID: {partner}'
        
        ring = get_marriage_ring(self.user_id)
        rd = RING_TYPES[ring['type']]
        
        embed = discord.Embed(title='💍 **СОСТОЯНИЕ БРАКА**', color=discord.Color.gold())
        embed.add_field(name='💕 Супруг/супруга', value=pname, inline=True)
        embed.add_field(name='💍 Кольцо', value=f'{rd["name"]} (+{ring["bonus"]})\n{rd["desc"]}', inline=True)
        embed.add_field(name='❤️ Очки любви', value=f'{love}', inline=True)
        embed.add_field(name='⏳ Вместе', value=f'{days} дн. {hours} ч.', inline=True)
        
        ach = []
        if duration >= 86400: ach.append('🎂 Первая годовщина')
        if duration >= 604800: ach.append('🌙 Медовый месяц')
        if duration >= 2592000: ach.append('🌟 Золотая свадьба')
        if love >= 100: ach.append('🕊️ Любовные птички')
        if love >= 500: ach.append('❤️‍🔥 Родственные души')
        if love >= 1000: ach.append('♾️ Вечная любовь')
        if ach:
            embed.add_field(name='🏆 Достижения', value='\n'.join(ach), inline=False)
        
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label='💕 Предложить брак', style=discord.ButtonStyle.blurple)
    async def propose_button(self, interaction, button):
        if is_married(self.user_id):
            await interaction.response.send_message('❌ Вы уже в браке!', ephemeral=True)
            return
        embed = discord.Embed(
            title='💕 **ПРЕДЛОЖЕНИЕ БРАКА**',
            description='Введите команду: `!предложить @пользователь`\n\n'
                        'Требования:\n'
                        '• 5000 монет на свадьбу\n'
                        '• Кольцо (купи в магазине колец)',
            color=discord.Color.pink()
        )
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label='💍 Магазин колец', style=discord.ButtonStyle.blurple)
    async def ring_shop_button(self, interaction, button):
        await interaction.response.edit_message(content='💍 **МАГАЗИН КОЛЕЦ**', view=RingShopView(self.user_id))

    @discord.ui.button(label='🎁 Подарить подарок', style=discord.ButtonStyle.blurple)
    async def gift_button(self, interaction, button):
        if not is_married(self.user_id):
            await interaction.response.send_message('❌ Вы не в браке!', ephemeral=True)
            return
        embed = discord.Embed(
            title='🎁 **ПОДАРИТЬ ПОДАРОК**',
            description='Введите команду: `!подарить @пользователь тип`\n\n'
                        'Доступные подарки:\n'
                        '• 💐 цветы - 100 монет (+5 любви)\n'
                        '• 🍫 шоколад - 200 монет (+10 любви)\n'
                        '• 🧸 игрушка - 500 монет (+20 любви)\n'
                        '• 💍 кольцо - 1000 монет (+30 любви)\n'
                        '• ✨ бриллиант - 5000 монет (+100 любви)',
            color=discord.Color.pink()
        )
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label='💔 Развод', style=discord.ButtonStyle.danger)
    async def divorce_button(self, interaction, button):
        if not is_married(self.user_id):
            await interaction.response.send_message('❌ Вы не в браке!', ephemeral=True)
            return
        embed = discord.Embed(
            title='💔 **РАЗВОД**',
            description='Стоимость развода: **5000 монет**\n\n'
                        'Введите команду: `!развод @пользователь`',
            color=discord.Color.red()
        )
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.red)
    async def back_button(self, interaction, button):
        await interaction.response.edit_message(content='🏠 **ГЛАВНОЕ МЕНЮ**', view=MainMenuView(self.user_id))

class RingShopView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=300)
        self.update_view()

    def update_view(self):
        self.clear_items()
        current = get_marriage_ring(self.user_id)
        
        embed = discord.Embed(title='💍 **МАГАЗИН КОЛЕЦ**', color=discord.Color.gold())
        embed.description = '⚠️ Для покупки кольца нужно состоять в браке!\n\n'
        
        for key, data in RING_TYPES.items():
            status = "✅ (активно)" if key == current['type'] else "📦"
            embed.add_field(
                name=f'{data["name"]} {status}',
                value=f'Бонус: +{data["bonus"]} к удаче\n📝 {data["desc"]}\n💰 Цена: {data["price"]} монет',
                inline=True
            )
        
        for key, data in RING_TYPES.items():
            if key != current['type']:
                btn = Button(label=data['name'], style=discord.ButtonStyle.secondary, custom_id=f'ring_{key}')
                btn.callback = self.buy_ring
                self.add_item(btn)
        
        back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id='back')
        back.callback = self.back_callback
        self.add_item(back)
        self.message = embed

    async def buy_ring(self, interaction):
        key = interaction.data['custom_id'].replace('ring_', '')
        data = RING_TYPES[key]
        
        if not is_married(self.user_id):
            embed = discord.Embed(title='❌ Ошибка', description='Сначала вступи в брак!', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        
        bal = get_balance(self.user_id)
        if bal < data['price']:
            embed = discord.Embed(title='❌ Ошибка', description=f'Нужно **{data["price"]}** монет, у тебя **{bal}**', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=self)
            return
        
        set_balance(self.user_id, bal - data['price'])
        update_marriage_ring(self.user_id, key)
        
        partner = get_partner(self.user_id)
        if partner:
            update_marriage_ring(partner, key)
        
        embed = discord.Embed(title='💍 Кольцо куплено!', description=f'Ты купил **{data["name"]}** за **{data["price"]}** монет!', color=discord.Color.gold())
        if partner:
            try:
                pu = await bot.fetch_user(partner)
                embed.add_field(name='💕 Подарок', value=f'{pu.mention} тоже получил(а) такое же кольцо!', inline=False)
            except:
                pass
        
        await interaction.response.edit_message(embed=embed, view=self)
        self.update_view()

    async def back_callback(self, interaction):
        await interaction.response.edit_message(content='💍 **СВАДЕБНАЯ СИСТЕМА**', view=MarriageMainView(self.user_id))

class CasinoView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=300)
        self.update_view()

    def update_view(self):
        self.clear_items()
        
        embed = discord.Embed(
            title='🎰 **КАЗИНО**',
            description='🎰 Слоты — 3 одинаковых = выигрыш x3-x10\n'
                        '♠️ Блэкджек — собери 21 очко x2\n'
                        '🎯 Рулетка — цвет x2, число x36\n'
                        '🎲 Крэпс — 7/11 выигрыш x2',
            color=discord.Color.gold()
        )
        
        games = [
            ('🎰 Слоты', SlotsView, 'Крути барабаны и выигрывай!'),
            ('♠️ Блэкджек', BlackjackView, 'Собери 21 очко и победи дилера!'),
            ('🎯 Рулетка', RouletteView, 'Ставь на цвет или число!'),
            ('🎲 Крэпс', CrapsView, 'Бросай кости и выигрывай!')
        ]
        
        for name, view_class, desc in games:
            btn = Button(label=name, style=discord.ButtonStyle.secondary, custom_id=f'casino_{name}')
            btn.callback = self.game_callback
            self.add_item(btn)
        
        back = Button(label='🔙 Назад', style=discord.ButtonStyle.red, custom_id='back')
        back.callback = self.back_callback
        self.add_item(back)
        self.message = embed

    async def game_callback(self, interaction):
        name = interaction.data['custom_id'].replace('casino_', '')
        views = {
            '🎰 Слоты': SlotsView,
            '♠️ Блэкджек': BlackjackView,
            '🎯 Рулетка': RouletteView,
            '🎲 Крэпс': CrapsView
        }
        view_class = views.get(name)
        if view_class:
            await interaction.response.edit_message(content=name, view=view_class(self.user_id))

    async def back_callback(self, interaction):
        await interaction.response.edit_message(content='🏠 **ГЛАВНОЕ МЕНЮ**', view=MainMenuView(self.user_id))

class SlotsView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=300)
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

    @discord.ui.button(label='💰 10', style=discord.ButtonStyle.green)
    async def bet_10(self, interaction, button):
        if get_balance(self.user_id) < 10:
            await interaction.response.send_message('❌ Недостаточно монет!', ephemeral=True)
            return
        self.bet = 10
        await self.play(interaction)

    @discord.ui.button(label='💰 50', style=discord.ButtonStyle.green)
    async def bet_50(self, interaction, button):
        if get_balance(self.user_id) < 50:
            await interaction.response.send_message('❌ Недостаточно монет!', ephemeral=True)
            return
        self.bet = 50
        await self.play(interaction)

    @discord.ui.button(label='💰 100', style=discord.ButtonStyle.green)
    async def bet_100(self, interaction, button):
        if get_balance(self.user_id) < 100:
            await interaction.response.send_message('❌ Недостаточно монет!', ephemeral=True)
            return
        self.bet = 100
        await self.play(interaction)

    async def play(self, interaction):
        bal = get_balance(self.user_id)
        if bal < self.bet:
            await interaction.response.send_message('❌ Недостаточно монет!', ephemeral=True)
            return
        set_balance(self.user_id, bal - self.bet)
        reels = self.spin()
        mult = self.check_win(reels)
        win = self.bet * mult
        if win > 0:
            set_balance(self.user_id, get_balance(self.user_id) + win)
        update_casino_stat(self.user_id, self.bet, win)
        embed = discord.Embed(title='🎰 СЛОТЫ', description=' | '.join(reels), color=discord.Color.gold())
        if win > 0:
            embed.add_field(name='🎉 ВЫИГРЫШ!', value=f'+{win} монет (x{mult})', inline=True)
        else:
            embed.add_field(name='😔 Проигрыш', value=f'-{self.bet} монет', inline=True)
        embed.add_field(name='💰 Баланс', value=f'{get_balance(self.user_id)} монет', inline=True)
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.red)
    async def back_button(self, interaction, button):
        await interaction.response.edit_message(content='🎰 **КАЗИНО**', view=CasinoView(self.user_id))

class BlackjackView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=300)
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
                result, winner = '❌ Перебор! Проигрыш!', 'dealer'
            elif dv > 21:
                result, winner = '✅ Дилер перебрал! Выигрыш!', 'player'
            elif pv > dv:
                result, winner = '✅ Выигрыш!', 'player'
            elif dv > pv:
                result, winner = '❌ Проигрыш!', 'dealer'
            else:
                result, winner = '🤝 Ничья!', 'draw'
            if winner == 'player':
                w = self.bet * 2
                set_balance(self.user_id, get_balance(self.user_id) + w)
                update_casino_stat(self.user_id, self.bet, w)
                embed.add_field(name='💰 Выигрыш', value=f'+{w} монет', inline=True)
            elif winner == 'dealer':
                update_casino_stat(self.user_id, self.bet, 0)
                embed.add_field(name='💰 Проигрыш', value=f'-{self.bet} монет', inline=True)
            else:
                set_balance(self.user_id, get_balance(self.user_id) + self.bet)
                update_casino_stat(self.user_id, self.bet, 0)
                embed.add_field(name='💰 Возврат', value=f'{self.bet} монет', inline=True)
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

    @discord.ui.button(label='💰 10', style=discord.ButtonStyle.green)
    async def bet_10(self, interaction, button):
        if self.state != 'betting':
            await interaction.response.send_message('⚠️ Игра уже началась!', ephemeral=True)
            return
        if get_balance(self.user_id) < 10:
            await interaction.response.send_message('❌ Недостаточно монет!', ephemeral=True)
            return
        self.bet = 10
        self.start_game()
        await self.show_game(interaction)

    @discord.ui.button(label='💰 50', style=discord.ButtonStyle.green)
    async def bet_50(self, interaction, button):
        if self.state != 'betting':
            await interaction.response.send_message('⚠️ Игра уже началась!', ephemeral=True)
            return
        if get_balance(self.user_id) < 50:
            await interaction.response.send_message('❌ Недостаточно монет!', ephemeral=True)
            return
        self.bet = 50
        self.start_game()
        await self.show_game(interaction)

    @discord.ui.button(label='💰 100', style=discord.ButtonStyle.green)
    async def bet_100(self, interaction, button):
        if self.state != 'betting':
            await interaction.response.send_message('⚠️ Игра уже началась!', ephemeral=True)
            return
        if get_balance(self.user_id) < 100:
            await interaction.response.send_message('❌ Недостаточно монет!', ephemeral=True)
            return
        self.bet = 100
        self.start_game()
        await self.show_game(interaction)

    @discord.ui.button(label='🃏 Взять карту', style=discord.ButtonStyle.blurple)
    async def hit(self, interaction, button):
        if self.state != 'playing':
            await interaction.response.send_message('⚠️ Игра уже закончена!', ephemeral=True)
            return
        self.player.append(self.get_card())
        if self.hand_value(self.player) >= 21:
            self.finish_game()
        await self.show_game(interaction)

    @discord.ui.button(label='⏹️ Остановиться', style=discord.ButtonStyle.red)
    async def stand(self, interaction, button):
        if self.state != 'playing':
            await interaction.response.send_message('⚠️ Игра уже закончена!', ephemeral=True)
            return
        self.finish_game()
        await self.show_game(interaction)

    @discord.ui.button(label='🔄 Новая игра', style=discord.ButtonStyle.gray)
    async def new_game(self, interaction, button):
        self.bet = 0
        self.player = []
        self.dealer = []
        self.state = 'betting'
        await self.show_game(interaction)

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.red)
    async def back_button(self, interaction, button):
        await interaction.response.edit_message(content='🎰 **КАЗИНО**', view=CasinoView(self.user_id))

class RouletteView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=300)
        self.bet = 0

    @discord.ui.button(label='💰 10', style=discord.ButtonStyle.green)
    async def bet_10(self, interaction, button):
        if get_balance(self.user_id) < 10:
            await interaction.response.send_message('❌ Недостаточно монет!', ephemeral=True)
            return
        self.bet = 10
        await self.choose(interaction)

    @discord.ui.button(label='💰 50', style=discord.ButtonStyle.green)
    async def bet_50(self, interaction, button):
        if get_balance(self.user_id) < 50:
            await interaction.response.send_message('❌ Недостаточно монет!', ephemeral=True)
            return
        self.bet = 50
        await self.choose(interaction)

    @discord.ui.button(label='💰 100', style=discord.ButtonStyle.green)
    async def bet_100(self, interaction, button):
        if get_balance(self.user_id) < 100:
            await interaction.response.send_message('❌ Недостаточно монет!', ephemeral=True)
            return
        self.bet = 100
        await self.choose(interaction)

    async def choose(self, interaction):
        embed = discord.Embed(title='🎯 РУЛЕТКА', description='Выбери ставку', color=discord.Color.green())
        embed.add_field(name='💰 Ставка', value=f'{self.bet} монет', inline=True)
        view = RouletteChoiceView(self.user_id, self.bet)
        await interaction.response.edit_message(embed=embed, view=view)

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.red)
    async def back_button(self, interaction, button):
        await interaction.response.edit_message(content='🎰 **КАЗИНО**', view=CasinoView(self.user_id))

class RouletteChoiceView(BaseView):
    def __init__(self, user_id, bet):
        super().__init__(user_id, timeout=300)
        self.bet = bet

    @discord.ui.button(label='🔴 Красное', style=discord.ButtonStyle.danger)
    async def red(self, interaction, button):
        await self.spin(interaction, 'красное')

    @discord.ui.button(label='⚫ Чёрное', style=discord.ButtonStyle.secondary)
    async def black(self, interaction, button):
        await self.spin(interaction, 'чёрное')

    @discord.ui.button(label='🔢 Число', style=discord.ButtonStyle.blurple)
    async def number(self, interaction, button):
        await interaction.response.send_modal(RouletteNumberModal(self.user_id, self.bet))

    async def spin(self, interaction, choice):
        set_balance(self.user_id, get_balance(self.user_id) - self.bet)
        num = random.randint(0, 36)
        color = 'красное' if num in [1,3,5,7,9,12,14,16,18,19,21,23,25,27,30,32,34,36] else 'чёрное' if num != 0 else 'зелёное'
        embed = discord.Embed(title='🎯 РУЛЕТКА', color=discord.Color.green())
        if choice == color:
            w = self.bet * 2
            set_balance(self.user_id, get_balance(self.user_id) + w)
            update_casino_stat(self.user_id, self.bet, w)
            embed.description = f'🎉 Выпало **{num}** ({color})! Выигрыш: {w} монет!'
            embed.color = discord.Color.green()
        else:
            update_casino_stat(self.user_id, self.bet, 0)
            embed.description = f'😔 Выпало **{num}** ({color})! Проигрыш: {self.bet} монет.'
            embed.color = discord.Color.red()
        embed.add_field(name='💰 Баланс', value=f'{get_balance(self.user_id)} монет', inline=True)
        await interaction.response.edit_message(embed=embed, view=RouletteView(self.user_id))

class RouletteNumberModal(Modal, title='🎯 Выбери число'):
    def __init__(self, user_id, bet):
        super().__init__()
        self.user_id = user_id
        self.bet = bet

    number = TextInput(label='Число от 0 до 36', placeholder='7', required=True, max_length=2)

    async def on_submit(self, interaction):
        try:
            num = int(self.number.value)
            if num < 0 or num > 36:
                embed = discord.Embed(title='❌ Ошибка', description='Число от 0 до 36!', color=discord.Color.red())
                await interaction.response.edit_message(embed=embed, view=RouletteView(self.user_id))
                return
            set_balance(self.user_id, get_balance(self.user_id) - self.bet)
            result = random.randint(0, 36)
            embed = discord.Embed(title='🎯 РУЛЕТКА', color=discord.Color.green())
            if num == result:
                w = self.bet * 36
                set_balance(self.user_id, get_balance(self.user_id) + w)
                update_casino_stat(self.user_id, self.bet, w)
                embed.description = f'🎉 Выпало **{result}**! Выигрыш: {w} монет!'
                embed.color = discord.Color.gold()
            else:
                update_casino_stat(self.user_id, self.bet, 0)
                embed.description = f'😔 Выпало **{result}**! Проигрыш: {self.bet} монет.'
                embed.color = discord.Color.red()
            embed.add_field(name='💰 Баланс', value=f'{get_balance(self.user_id)} монет', inline=True)
            await interaction.response.edit_message(embed=embed, view=RouletteView(self.user_id))
        except ValueError:
            embed = discord.Embed(title='❌ Ошибка', description='Введи корректное число!', color=discord.Color.red())
            await interaction.response.edit_message(embed=embed, view=RouletteView(self.user_id))

class CrapsView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=300)
        self.bet = 0
        self.point = 0

    @discord.ui.button(label='💰 10', style=discord.ButtonStyle.green)
    async def bet_10(self, interaction, button):
        if get_balance(self.user_id) < 10:
            await interaction.response.send_message('❌ Недостаточно монет!', ephemeral=True)
            return
        self.bet = 10
        await self.roll(interaction)

    @discord.ui.button(label='💰 50', style=discord.ButtonStyle.green)
    async def bet_50(self, interaction, button):
        if get_balance(self.user_id) < 50:
            await interaction.response.send_message('❌ Недостаточно монет!', ephemeral=True)
            return
        self.bet = 50
        await self.roll(interaction)

    @discord.ui.button(label='💰 100', style=discord.ButtonStyle.green)
    async def bet_100(self, interaction, button):
        if get_balance(self.user_id) < 100:
            await interaction.response.send_message('❌ Недостаточно монет!', ephemeral=True)
            return
        self.bet = 100
        await self.roll(interaction)

    async def roll(self, interaction):
        set_balance(self.user_id, get_balance(self.user_id) - self.bet)
        d1, d2 = random.randint(1, 6), random.randint(1, 6)
        total = d1 + d2
        embed = discord.Embed(title='🎲 КРЭПС', description=f'🎲 {d1} + {d2} = **{total}**', color=discord.Color.blue())
        if total in [7, 11]:
            w = self.bet * 2
            set_balance(self.user_id, get_balance(self.user_id) + w)
            update_casino_stat(self.user_id, self.bet, w)
            embed.description += f'\n🎉 Выигрыш: {w} монет!'
            embed.color = discord.Color.green()
        elif total in [2, 3, 12]:
            update_casino_stat(self.user_id, self.bet, 0)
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

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.red)
    async def back_button(self, interaction, button):
        await interaction.response.edit_message(content='🎰 **КАЗИНО**', view=CasinoView(self.user_id))

class CrapsPointView(BaseView):
    def __init__(self, user_id, bet, point):
        super().__init__(user_id, timeout=300)
        self.bet = bet
        self.point = point

    @discord.ui.button(label='🎲 Бросить ещё раз', style=discord.ButtonStyle.green)
    async def roll_again(self, interaction, button):
        d1, d2 = random.randint(1, 6), random.randint(1, 6)
        total = d1 + d2
        embed = discord.Embed(title='🎲 КРЭПС', description=f'🎲 {d1} + {d2} = **{total}**\nПоинт: **{self.point}**', color=discord.Color.blue())
        if total == self.point:
            w = self.bet * 2
            set_balance(self.user_id, get_balance(self.user_id) + w)
            update_casino_stat(self.user_id, self.bet, w)
            embed.description += f'\n🎉 Выигрыш: {w} монет!'
            embed.color = discord.Color.green()
        elif total == 7:
            update_casino_stat(self.user_id, self.bet, 0)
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

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.red)
    async def back_button(self, interaction, button):
        await interaction.response.edit_message(content='🎰 **КАЗИНО**', view=CasinoView(self.user_id))

class AdminMenuView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=300)

    async def interaction_check(self, interaction):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message('❌ Это меню не для тебя!', ephemeral=True)
            return False
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message('❌ Нет прав администратора!', ephemeral=True)
            return False
        return True

    @discord.ui.button(label='🏪 Добавить предмет', style=discord.ButtonStyle.blurple)
    async def add_item(self, interaction, button):
        await interaction.response.send_message(
            '📝 `!создать_предмет Название 100`\n'
            'Пример: `!создать_предмет Золотой слиток 500`\n\n'
            '📊 Создаёт новый предмет в магазине',
            ephemeral=True
        )

    @discord.ui.button(label='🗑️ Удалить предмет', style=discord.ButtonStyle.red)
    async def delete_item(self, interaction, button):
        await interaction.response.send_message(
            '📝 `!удалить_предмет Название`\n'
            'Пример: `!удалить_предмет Золотой слиток`\n\n'
            '🗑️ Удаляет предмет из магазина',
            ephemeral=True
        )

    @discord.ui.button(label='💰 Выдать монеты', style=discord.ButtonStyle.green)
    async def give_money(self, interaction, button):
        await interaction.response.send_message(
            '📝 `!выдать @пользователь 1000`\n'
            'Пример: `!выдать @Имя 500`\n\n'
            '💸 Выдаёт монеты указанному пользователю',
            ephemeral=True
        )

    @discord.ui.button(label='🗑️ Забрать монеты', style=discord.ButtonStyle.red)
    async def take_money(self, interaction, button):
        await interaction.response.send_message(
            '📝 `!забрать @пользователь 500`\n'
            'Пример: `!забрать @Имя 100`\n\n'
            '💰 Забирает монеты у пользователя',
            ephemeral=True
        )

    @discord.ui.button(label='🔨 Управление крафтами', style=discord.ButtonStyle.blurple)
    async def crafting_admin(self, interaction, button):
        await interaction.response.send_message(
            '📝 **Создать:** `!создать_крафт Результат | Кол-во | Ингр1:Кол-во | Ингр2:Кол-во`\n'
            '📝 **Удалить:** `!удалить_крафт ID`\n'
            '📝 **Список:** `!список_крафтов`\n\n'
            '🔨 Управление рецептами крафта',
            ephemeral=True
        )

    @discord.ui.button(label='🗑️ Вайп', style=discord.ButtonStyle.danger)
    async def wipe(self, interaction, button):
        embed = discord.Embed(
            title='⚠️ **ПОДТВЕРЖДЕНИЕ ВАЙПА**',
            description='ВСЕ данные будут удалены!\n\n'
                        '⚠️ **ЭТО НЕЛЬЗЯ ОТМЕНИТЬ!**\n\n'
                        'Используй команду `!вайп` для подтверждения',
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label='🔙 Назад', style=discord.ButtonStyle.gray)
    async def back_button(self, interaction, button):
        await interaction.response.edit_message(content='🏠 **ГЛАВНОЕ МЕНЮ**', view=MainMenuView(self.user_id))

# ===============================
# КЛАССЫ ДЛЯ ПОДТВЕРЖДЕНИЯ
# ===============================

class WipeConfirmView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=60)

    @discord.ui.button(label='✅ Подтвердить', style=discord.ButtonStyle.danger)
    async def confirm(self, interaction, button):
        tables = ['users', 'inventory', 'shop', 'cooldowns', 'fishing_cooldowns', 'mine_cooldowns',
                  'hunting_cooldowns', 'hunting_weapons', 'hunting_camouflage', 'crafting_recipes',
                  'marriages', 'marriage_rings', 'marriage_proposals', 'marriage_gifts',
                  'blackjack_games', 'slot_cooldowns', 'casino_stats', 'divorce_stats']
        for t in tables:
            try:
                cursor.execute(f'DELETE FROM {t}')
            except:
                pass
        conn.commit()
        embed = discord.Embed(title='🗑️ **ВАЙП ВЫПОЛНЕН!**',
                              description='Все данные полностью очищены!', color=discord.Color.green())
        await interaction.response.edit_message(embed=embed, view=None)

    @discord.ui.button(label='❌ Отмена', style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction, button):
        embed = discord.Embed(title='❌ **ВАЙП ОТМЕНЁН**', description='Данные не были затронуты.', color=discord.Color.blue())
        await interaction.response.edit_message(embed=embed, view=None)

# ===============================
# КЛАСС ДЛЯ ПРЕДЛОЖЕНИЯ БРАКА
# ===============================

class MarriageProposalView(BaseView):
    def __init__(self, from_user, to_user):
        super().__init__(to_user, timeout=300)
        self.from_user = from_user
        self.to_user = to_user

    @discord.ui.button(label='💕 Принять', style=discord.ButtonStyle.green)
    async def accept(self, interaction, button):
        bal = get_balance(self.from_user)
        if bal < 5000:
            await interaction.response.send_message(f'❌ У <@{self.from_user}> недостаточно монет! Нужно 5000.', ephemeral=True)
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
            title='💕 **ПОЗДРАВЛЯЕМ С БРАКОМ!**',
            description=f'{interaction.user.mention} и <@{self.from_user}> теперь муж и жена! 💕',
            color=discord.Color.gold()
        )
        embed.add_field(name='💍 Кольца', value='Бронзовые кольца (можно улучшить)', inline=True)
        await interaction.response.edit_message(embed=embed, view=None)

    @discord.ui.button(label='❌ Отказать', style=discord.ButtonStyle.red)
    async def decline(self, interaction, button):
        cursor.execute('UPDATE marriage_proposals SET status = "declined" WHERE from_user = ? AND to_user = ?',
                       (self.from_user, self.to_user))
        conn.commit()
        embed = discord.Embed(title='❌ **ПРЕДЛОЖЕНИЕ ОТКЛОНЕНО**',
                              description=f'{interaction.user.mention} отклонил(а) предложение брака.',
                              color=discord.Color.red())
        await interaction.response.edit_message(embed=embed, view=None)

# ===============================
# ГЛАВНОЕ МЕНЮ
# ===============================

class MainMenuView(BaseView):
    def __init__(self, user_id):
        super().__init__(user_id, timeout=300)

    @discord.ui.button(label='💰 Баланс', style=discord.ButtonStyle.green)
    async def balance_button(self, interaction, button):
        bal = get_balance(self.user_id)
        embed = discord.Embed(
            title='💰 **ТВОЙ БАЛАНС**',
            description=f'У тебя **{bal}** монет 💰\n\nПродолжай зарабатывать!\n'
                        f'💰 Используй команды: !работа, !рыбалка, !шахта',
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label='🎣 Рыбалка', style=discord.ButtonStyle.blurple)
    async def fishing_button(self, interaction, button):
        await interaction.response.edit_message(
            content='🎣 **РЫБАЛКА**\n⏳ Кулдаун: 20 секунд\n🐟 Лови рыбу, продавай и богатей!',
            view=FishingView(self.user_id)
        )

    @discord.ui.button(label='⛏️ Шахта', style=discord.ButtonStyle.blurple)
    async def mine_button(self, interaction, button):
        await interaction.response.edit_message(
            content='⛏️ **ШАХТА**\n⏳ Кулдаун: 1 минута\n💎 Добывай руду и становись богаче!',
            view=MineView(self.user_id)
        )

    @discord.ui.button(label='🏹 Охота', style=discord.ButtonStyle.blurple)
    async def hunting_button(self, interaction, button):
        await interaction.response.edit_message(
            content='🏹 **ОХОТА**\n⏳ Кулдаун: 15 минут\n🏆 Охотись на дичь и получай трофеи!',
            view=HuntingMainView(self.user_id)
        )

    @discord.ui.button(label='🏭 Завод', style=discord.ButtonStyle.gray)
    async def factory_button(self, interaction, button):
        await interaction.response.edit_message(
            content='🏭 **ЗАВОД**\n⏳ Кулдаун: 30 секунд\n🔧 Работай и получай стабильный доход!',
            view=FactoryView(self.user_id)
        )

    @discord.ui.button(label='🏪 Магазин', style=discord.ButtonStyle.blurple)
    async def shop_button(self, interaction, button):
        await interaction.response.edit_message(
            content='🛒 **МАГАЗИН**\n📦 Покупай нужные предметы!',
            view=ShopView(self.user_id)
        )

    @discord.ui.button(label='💍 Свадьба', style=discord.ButtonStyle.blurple)
    async def marriage_button(self, interaction, button):
        await interaction.response.edit_message(
            content='💍 **СВАДЕБНАЯ СИСТЕМА**\n💕 Найди свою любовь!',
            view=MarriageMainView(self.user_id)
        )

    @discord.ui.button(label='🔨 Крафтинг', style=discord.ButtonStyle.gray)
    async def crafting_button(self, interaction, button):
        await interaction.response.edit_message(
            content='🔨 **КРАФТИНГ**\n🔧 Создавай новые предметы из ресурсов!',
            view=CraftingView(self.user_id)
        )

    @discord.ui.button(label='🎒 Инвентарь', style=discord.ButtonStyle.gray)
    async def inventory_button(self, interaction, button):
        await interaction.response.edit_message(
            content='🎒 **ИНВЕНТАРЬ**\n📦 Все твои предметы в одном месте!',
            view=InventoryView(self.user_id)
        )

    @discord.ui.button(label='🎰 Казино', style=discord.ButtonStyle.blurple)
    async def casino_button(self, interaction, button):
        await interaction.response.edit_message(
            content='🎰 **КАЗИНО**\n🎲 Рискни и выиграй!',
            view=CasinoView(self.user_id)
        )

    @discord.ui.button(label='💸 Передать', style=discord.ButtonStyle.gray)
    async def transfer_button(self, interaction, button):
        await interaction.response.edit_message(
            content='💸 **ПЕРЕДАТЬ МОНЕТЫ**\n💎 Делись богатством с друзьями!',
            view=TransferView(self.user_id)
        )

    @discord.ui.button(label='🏆 Топы', style=discord.ButtonStyle.blurple)
    async def top_button(self, interaction, button):
        await interaction.response.edit_message(
            content='🏆 **ТОПЫ**\n📊 Смотри кто богаче и круче!',
            view=TopView(self.user_id)
        )

    @discord.ui.button(label='🔧 Админ', style=discord.ButtonStyle.danger)
    async def admin_button(self, interaction, button):
        if interaction.user.guild_permissions.administrator:
            await interaction.response.edit_message(
                content='🔧 **АДМИН-МЕНЮ**\n⚙️ Управление ботом',
                view=AdminMenuView(self.user_id)
            )
        else:
            await interaction.response.send_message('❌ У тебя нет прав администратора!', ephemeral=True)

# ===============================
# КОМАНДЫ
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
                    f'• 🏭 Работать на заводе (КД: 30 сек)\n'
                    f'• 🎰 Играть в казино\n'
                    f'• 💍 Найти любовь\n'
                    f'• 🔨 Крафтить предметы\n\n'
                    f'💰 Удачи в приключениях!',
        color=discord.Color.blue()
    )
    await ctx.send(embed=embed, view=MainMenuView(ctx.author.id))

@bot.command()
async def топ(ctx):
    embed = discord.Embed(
        title='🏆 **ТОПЫ**',
        description='Нажми на кнопку ниже, чтобы увидеть топы!',
        color=discord.Color.gold()
    )
    await ctx.send(embed=embed, view=TopView(ctx.author.id))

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
        await ctx.send(f'❌ Не хватает монет! Нужно **{amount}**, у тебя **{bal}**')
        return
    set_balance(ctx.author.id, bal - amount)
    set_balance(member.id, get_balance(member.id) + amount)
    await ctx.send(f'✅ Ты передал **{amount}** монет {member.mention}!')

@bot.command()
async def предложить(ctx, member: discord.Member):
    if member.id == ctx.author.id:
        await ctx.send('❌ Нельзя предложить брак самому себе!')
        return
    if is_married(ctx.author.id):
        await ctx.send('❌ Вы уже в браке!')
        return
    if is_married(member.id):
        await ctx.send(f'❌ {member.mention} уже в браке!')
        return
    bal = get_balance(ctx.author.id)
    if bal < 5000:
        await ctx.send(f'❌ Нужно **5000** монет, у тебя **{bal}**')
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
        title='💕 **ПРЕДЛОЖЕНИЕ БРАКА!**',
        description=f'{ctx.author.mention} предлагает тебе стать его/её супругой/супругом! 💕',
        color=discord.Color.pink()
    )
    embed.add_field(name='💰 Стоимость', value='5000 монет (списывается у инициатора)', inline=True)
    view = MarriageProposalView(ctx.author.id, member.id)
    await ctx.send(f'{member.mention}', embed=embed, view=view)

@bot.command()
async def подарить(ctx, member: discord.Member, *, gift_type: str):
    if not is_married(ctx.author.id):
        await ctx.send('❌ Вы не в браке!')
        return
    if get_partner(ctx.author.id) != member.id:
        await ctx.send('❌ Это не ваш супруг/супруга!')
        return
    gifts = {'цветы': (100, 5, '💐', 'Красивый букет цветов'), 
             'шоколад': (200, 10, '🍫', 'Вкусный шоколад'), 
             'игрушка': (500, 20, '🧸', 'Мягкая игрушка'),
             'кольцо': (1000, 30, '💍', 'Красивое кольцо'),
             'бриллиант': (5000, 100, '✨', 'Драгоценный бриллиант')}
    if gift_type not in gifts:
        await ctx.send(f'❌ Доступные подарки: {", ".join(gifts.keys())}')
        return
    price, love, emoji, desc = gifts[gift_type]
    bal = get_balance(ctx.author.id)
    if bal < price:
        await ctx.send(f'❌ Нужно **{price}** монет, у тебя **{bal}**')
        return
    set_balance(ctx.author.id, bal - price)
    add_love_points(ctx.author.id, love)
    embed = discord.Embed(title='🎁 **ПОДАРОК ОТПРАВЛЕН!**',
                          description=f'{ctx.author.mention} подарил(а) **{emoji} {gift_type}** {member.mention}!\n{desc}',
                          color=discord.Color.green())
    embed.add_field(name='❤️ Очки любви', value=f'+{love}', inline=True)
    await ctx.send(embed=embed)

@bot.command()
async def развод(ctx, member: discord.Member):
    if not is_married(ctx.author.id):
        await ctx.send('❌ Вы не в браке!')
        return
    if get_partner(ctx.author.id) != member.id:
        await ctx.send('❌ Это не ваш супруг/супруга!')
        return
    bal = get_balance(ctx.author.id)
    if bal < 5000:
        await ctx.send(f'❌ Нужно **5000** монет, у тебя **{bal}**')
        return
    set_balance(ctx.author.id, bal - 5000)
    update_divorce_stat(ctx.author.id)
    update_divorce_stat(member.id)
    success, msg = divorce(ctx.author.id)
    embed = discord.Embed(title='💔 **БРАК РАСТОРГНУТ**',
                          description=f'{ctx.author.mention} и {member.mention} больше не муж и жена.',
                          color=discord.Color.red())
    embed.add_field(name='💰 Потрачено', value='5000 монет', inline=True)
    await ctx.send(embed=embed)

@bot.command()
async def супруг(ctx):
    if not is_married(ctx.author.id):
        await ctx.send('❌ Вы не в браке!')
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
    embed = discord.Embed(title='💍 **ТВОЙ СУПРУГ/СУПРУГА**', color=discord.Color.gold())
    embed.add_field(name='👤 Имя', value=pname, inline=True)
    embed.add_field(name='💍 Кольцо', value=rd['name'], inline=True)
    embed.add_field(name='❤️ Очки любви', value=love, inline=True)
    embed.add_field(name='⏳ Вместе', value=f'{days} дней', inline=True)
    await ctx.send(embed=embed)

# ===============================
# АДМИН-КОМАНДЫ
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
        await ctx.send(f'✅ Предмет **{name}** добавлен за **{price}** монет!')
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
async def добавить_описание(ctx, *, args: str):
    try:
        name, desc = args.split(' | ', 1)
        cursor.execute('UPDATE shop SET description = ? WHERE item_name = ?', (desc, name))
        conn.commit()
        await ctx.send(f'✅ Добавлено описание для **{name}**: "{desc}"' if cursor.rowcount > 0 else f'❌ Предмет **{name}** не найден.')
    except:
        await ctx.send('❌ Используй: `!добавить_описание Название | Описание`')

@bot.command()
@commands.has_permissions(administrator=True)
async def выдать(ctx, member: discord.Member, amount: int):
    set_balance(member.id, get_balance(member.id) + amount)
    await ctx.send(f'✅ Выдано **{amount}** монет {member.mention}!')

@bot.command()
@commands.has_permissions(administrator=True)
async def забрать(ctx, member: discord.Member, amount: int):
    bal = get_balance(member.id)
    if bal < amount:
        await ctx.send(f'❌ У {member.mention} недостаточно монет.')
        return
    set_balance(member.id, bal - amount)
    await ctx.send(f'🗑️ Забрано **{amount}** монет у {member.mention}.')

@bot.command()
@commands.has_permissions(administrator=True)
async def создать_крафт(ctx, *, args: str):
    try:
        parts = [p.strip() for p in args.split('|')]
        if len(parts) < 2:
            await ctx.send('❌ Используй: `!создать_крафт Результат | Кол-во | Ингр1:Кол-во | Ингр2:Кол-во`')
            return
        result, qty = parts[0], int(parts[1])
        ings = {}
        for p in parts[2:]:
            if p:
                n, q = p.split(':')
                ings[n.strip()] = int(q.strip())
        ing_list = list(ings.items()) + [(None, 0)] * (4 - len(ings))
        cursor.execute('''
            INSERT INTO crafting_recipes 
            (result_item, result_quantity, ingredient1, ingredient1_qty, 
             ingredient2, ingredient2_qty, ingredient3, ingredient3_qty, 
             ingredient4, ingredient4_qty)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (result, qty, ing_list[0][0], ing_list[0][1], ing_list[1][0], ing_list[1][1],
              ing_list[2][0], ing_list[2][1], ing_list[3][0], ing_list[3][1]))
        conn.commit()
        await ctx.send(f'✅ Рецепт создан! **{result}** x{qty}')
    except Exception as e:
        await ctx.send(f'❌ Ошибка: {e}')

@bot.command()
@commands.has_permissions(administrator=True)
async def удалить_крафт(ctx, recipe_id: int):
    if delete_recipe(recipe_id):
        await ctx.send(f'🗑️ Рецепт #{recipe_id} удалён.')
    else:
        await ctx.send(f'❌ Рецепт #{recipe_id} не найден.')

@bot.command()
@commands.has_permissions(administrator=True)
async def список_крафтов(ctx):
    recipes = get_all_recipes()
    if not recipes:
        await ctx.send('📭 Рецептов пока нет!')
        return
    embed = discord.Embed(title='🔨 **СПИСОК РЕЦЕПТОВ**', color=discord.Color.orange())
    for r in recipes:
        ings = []
        for i in range(3, 11, 2):
            if r[i] and r[i+1] > 0:
                ings.append(f"{r[i]} x{r[i+1]}")
        embed.add_field(name=f"#{r[0]} → {r[1]} x{r[2]}", value=f"📋 {', '.join(ings)}", inline=False)
    await ctx.send(embed=embed)

@bot.command()
@commands.has_permissions(administrator=True)
async def вайп(ctx):
    embed = discord.Embed(
        title='⚠️ **ПОДТВЕРЖДЕНИЕ ВАЙПА**',
        description='ВСЕ данные будут удалены!\n\n⚠️ **ЭТО НЕЛЬЗЯ ОТМЕНИТЬ!**',
        color=discord.Color.red()
    )
    view = WipeConfirmView(ctx.author.id)
    await ctx.send(embed=embed, view=view)

# ===============================
# ЗАПУСК БОТА
# ===============================

if __name__ == "__main__":
    try:
        bot.run(TOKEN)
    except Exception as e:
        print(f"❌ Ошибка: {e}")