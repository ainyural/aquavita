import logging
import sqlite3

from config import DB_PATH

logger = logging.getLogger(__name__)


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id  INTEGER PRIMARY KEY,
                weight   INTEGER,
                wake_up  TEXT,
                sleep_time TEXT,
                portion  INTEGER,
                count    INTEGER,
                total_ml INTEGER
            )
        ''')
        conn.commit()
    logger.info("База данных инициализирована.")


def save_user(user_id: int, weight: int, wake: str, sleep: str,
              portion: int, count: int, total: int) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO users
                (user_id, weight, wake_up, sleep_time, portion, count, total_ml)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, weight, wake, sleep, portion, count, total))
        conn.commit()


def get_user(user_id: int) -> dict | None:
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            'SELECT weight, wake_up, sleep_time, portion, count, total_ml '
            'FROM users WHERE user_id = ?',
            (user_id,)
        )
        row = cursor.fetchone()
    if row:
        return {
            'weight':     row[0],
            'wake_up':    row[1],
            'sleep_time': row[2],
            'portion':    row[3],
            'count':      row[4],
            'total_ml':   row[5],
        }
    return None


def delete_user(user_id: int) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM users WHERE user_id = ?', (user_id,))
        conn.commit()


def get_all_users() -> list[tuple]:
    """Возвращает список (user_id, wake_up, sleep_time, portion, count)."""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            'SELECT user_id, wake_up, sleep_time, portion, count FROM users'
        )
        return cursor.fetchall()
