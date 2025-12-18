import sqlite3
import random
from datetime import datetime, timedelta

PIRATE_NAMES = [
    "Чорна Борода", "Енн Бонні", "Джон Сілвер", "Мері Рід", "Калліко Джек",
    "Генрі Морган", "Френсіс Дрейк", "Вільям Кідд", "Бартоломью Робертс",
    "Едвард Лоу", "Чарльз Вейн", "Бенджамін Горніголд", "Стід Боннет",
    "Семюель Белламі", "Жан Лафіт", "Рене Монбарс", "Франсуа Л'Олоне"
]

SHIP_NAMES = [
    "Чорна Перлина", "Помста Королеви Анни", "Веселий Роджер",
    "Морський Вовк", "Летючий Голландець", "Королівська Фортуна",
    "Гордість Карибів", "Морський Яструб"
]

LOCATIONS = [
    ("Острів Черепів", 18.4, -70.1, 9),
    ("Затока Мертвих", 20.2, -65.9, 7),
    ("Коралові Рифи", 15.9, -72.3, 5),
    ("Печера Лева", 19.5, -68.2, 8),
    ("Острів Тортуга", 20.5, -73.0, 4)
]

TREASURE_TYPES = [
    ("Золоті монети", 50.0),
    ("Срібло", 15.0),
    ("Дорогоцінні камені", 500.0),
    ("Перли", 100.0),
    ("Антикваріат", 300.0)
]

TREASURE_NAMES = [
    "Скарб Капітана Кідда",
    "Золото Ацтеків",
    "Срібний Флот",
    "Перли Карибів",
    "Скриня Блекбірда"
]

SHIP_CONDITIONS = ["Відмінний", "Добрий", "Потребує ремонту"]

ROLES = ["Командир", "Навігатор", "Шукач", "Охоронець", "Помічник"]

def generate_large_dataset():
    conn = sqlite3.connect("treasure_oltp.db")
    cursor = conn.cursor()

    cursor.execute("DELETE FROM expedition_crew")
    cursor.execute("DELETE FROM expeditions")
    cursor.execute("DELETE FROM treasures")
    cursor.execute("DELETE FROM treasure_types")
    cursor.execute("DELETE FROM locations")
    cursor.execute("DELETE FROM ships")
    cursor.execute("DELETE FROM pirates")
    conn.commit()

    pirates = []
    for name in PIRATE_NAMES:
        cursor.execute("""
            INSERT INTO pirates (name, rank, experience_years, treasure_share_percent)
            VALUES (?, 'Капітан', ?, ?)
        """, (name, random.randint(5, 30), random.uniform(20, 35)))
        pirates.append(cursor.lastrowid)
    conn.commit()

    ships = []
    for ship_name in SHIP_NAMES:
        cursor.execute("""
            INSERT INTO ships (ship_name, captain_id, capacity_kg, condition, launch_year)
            VALUES (?, ?, ?, ?, ?)
        """, (
            ship_name,
            random.choice(pirates),
            random.uniform(3000, 6000),
            random.choice(SHIP_CONDITIONS),
            random.randint(1680, 1720)
        ))
        ships.append(cursor.lastrowid)
    conn.commit()

    locations = []
    for name, lat, lon, danger in LOCATIONS:
        cursor.execute("""
            INSERT INTO locations (location_name, latitude, longitude, danger_level)
            VALUES (?, ?, ?, ?)
        """, (name, lat, lon, danger))
        locations.append((cursor.lastrowid, danger))
    conn.commit()

    treasure_types = []
    for name, value in TREASURE_TYPES:
        cursor.execute("""
            INSERT INTO treasure_types (type_name, base_value_per_unit)
            VALUES (?, ?)
        """, (name, value))
        treasure_types.append((cursor.lastrowid, value))
    conn.commit()

    treasures = []
    for i in range(30):
        type_id, base_value = random.choice(treasure_types)
        location_id, danger = random.choice(locations)

        cursor.execute("""
            INSERT INTO treasures (treasure_name, type_id, location_id, estimated_value)
            VALUES (?, ?, ?, ?)
        """, (
            f"{random.choice(TREASURE_NAMES)} #{i+1}",
            type_id,
            location_id,
            base_value * random.uniform(500, 3000)
        ))
        treasures.append(cursor.lastrowid)
    conn.commit()

    start = datetime(2020, 1, 1)

    for i in range(120):
        ship_id = random.choice(ships)
        treasure_id = random.choice(treasures)
        start_date = start + timedelta(days=i * 7)
        duration = random.randint(10, 60)
        end_date = start_date + timedelta(days=duration)

        cursor.execute("""
            INSERT INTO expeditions (expedition_name, ship_id, treasure_id, start_date, end_date, success_rate)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            f"Експедиція #{i+1}",
            ship_id,
            treasure_id,
            start_date.date(),
            end_date.date(),
            random.randint(30, 100)
        ))

        expedition_id = cursor.lastrowid

        crew = random.sample(pirates, random.randint(3, 5))
        for j, pirate_id in enumerate(crew):
            cursor.execute("""
                INSERT INTO expedition_crew (expedition_id, pirate_id, role)
                VALUES (?, ?, ?)
            """, (expedition_id, pirate_id, ROLES[j]))

    conn.commit()
    conn.close()

if __name__ == "__main__":
    generate_large_dataset()
