"""
Скрипт ініціалізації OLTP та DWH баз даних
"""

import sqlite3
import os


def create_oltp_database():
    """Створення OLTP бази даних"""
    print("Створення OLTP бази даних")

    with open("oltp_source.sql", "r", encoding="utf-8") as f:
        sql_script = f.read()

    conn = sqlite3.connect("treasure_oltp.db")
    cursor = conn.cursor()
    cursor.executescript(sql_script)
    conn.commit()
    conn.close()

    print("OLTP база даних створена")


def create_dwh_database():
    """Створення DWH бази даних"""
    print("Створення DWH бази даних")

    with open("schema.sql", "r", encoding="utf-8") as f:
        sql_script = f.read()

    conn = sqlite3.connect("treasure_dwh.db")
    cursor = conn.cursor()
    cursor.executescript(sql_script)
    conn.commit()
    conn.close()

    print("DWH база даних створена")


def check_databases():
    """Перевірка наявності та базової структури баз даних"""
    print("Перевірка баз даних")

    # Перевірка OLTP
    if os.path.exists("treasure_oltp.db"):
        conn = sqlite3.connect("treasure_oltp.db")
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT COUNT(*) FROM pirates")
            count = cursor.fetchone()[0]
            print(f"OLTP база доступна. Кількість піратів: {count}")
        except sqlite3.OperationalError:
            print("OLTP база створена, але таблиці порожні або відсутні")
        finally:
            conn.close()
    else:
        print("OLTP база не знайдена")

    # Перевірка DWH
    if os.path.exists("treasure_dwh.db"):
        conn = sqlite3.connect("treasure_dwh.db")
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT COUNT(*) FROM dim_date")
            count = cursor.fetchone()[0]
            print(f"DWH база доступна. Записів у dim_date: {count}")
        except sqlite3.OperationalError:
            print("DWH база створена, але таблиці порожні або відсутні")
        finally:
            conn.close()
    else:
        print("DWH база не знайдена")


if __name__ == "__main__":
    print("Ініціалізація баз даних")import sqlite3
import os


def create_oltp_database():
    print("Створення OLTP бази даних")

    with open("oltp_source.sql", "r", encoding="utf-8") as f:
        sql_script = f.read()

    conn = sqlite3.connect("treasure_oltp.db")
    cursor = conn.cursor()
    cursor.executescript(sql_script)
    conn.commit()
    conn.close()

    print("OLTP база даних створена")


def create_dwh_database():
    print("Створення DWH бази даних")

    with open("schema.sql", "r", encoding="utf-8") as f:
        sql_script = f.read()

    conn = sqlite3.connect("treasure_dwh.db")
    cursor = conn.cursor()
    cursor.executescript(sql_script)
    conn.commit()
    conn.close()

    print("DWH база даних створена")


def check_databases():
    print("Перевірка баз даних")

    if os.path.exists("treasure_oltp.db"):
        conn = sqlite3.connect("treasure_oltp.db")
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT COUNT(*) FROM pirates")
            count = cursor.fetchone()[0]
            print(f"OLTP база доступна. Кількість піратів: {count}")
        except sqlite3.OperationalError:
            print("OLTP база створена, але таблиці порожні або відсутні")
        finally:
            conn.close()
    else:
        print("OLTP база не знайдена")

    if os.path.exists("treasure_dwh.db"):
        conn = sqlite3.connect("treasure_dwh.db")
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT COUNT(*) FROM dim_date")
            count = cursor.fetchone()[0]
            print(f"DWH база доступна. Записів у dim_date: {count}")
        except sqlite3.OperationalError:
            print("DWH база створена, але таблиці порожні або відсутні")
        finally:
            conn.close()
    else:
        print("DWH база не знайдена")


if __name__ == "__main__":
    print("Ініціалізація баз даних")

    try:
        create_oltp_database()
        create_dwh_database()
        check_databases()
        print("Ініціалізація завершена")
    except FileNotFoundError as e:
        print(f"Помилка: файл не знайдено ({e})")
    except Exception as e:
        print(f"Помилка виконання: {e}")


    try:
        create_oltp_database()
        create_dwh_database()
        check_databases()
        print("Ініціалізація завершена")
    except FileNotFoundError as e:
        print(f"Помилка: файл не знайдено ({e})")
    except Exception as e:
        print(f"Помилка виконання: {e}")
