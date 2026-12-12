import sqlite3
from contextlib import contextmanager

from config import DATABASE_PATH, MAX_HISTORY_MESSAGES


@contextmanager
def get_connection():
    connection = sqlite3.connect(DATABASE_PATH, timeout=30)
    connection.row_factory = sqlite3.Row

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_messages_user_id
            ON messages(user_id, id)
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS banned_users (
                user_id INTEGER PRIMARY KEY,
                banned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


def register_user(user_id: int):
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO users (user_id)
            VALUES (?)
            ON CONFLICT(user_id)
            DO UPDATE SET last_seen = CURRENT_TIMESTAMP
        """, (user_id,))


def save_message(user_id: int, role: str, content: str):
    if role not in ("user", "assistant"):
        raise ValueError("Invalid message role")
    if not isinstance(content, str):
        raise TypeError("Message content must be text")

    with get_connection() as conn:
        conn.execute("""
            INSERT INTO messages (user_id, role, content)
            VALUES (?, ?, ?)
        """, (user_id, role, content))


def get_history(user_id: int):
    limit = max(1, int(MAX_HISTORY_MESSAGES))

    with get_connection() as conn:
        rows = conn.execute("""
            SELECT role, content
            FROM (
                SELECT id, role, content
                FROM messages
                WHERE user_id = ?
                ORDER BY id DESC
                LIMIT ?
            )
            ORDER BY id ASC
        """, (user_id, limit)).fetchall()

    return [{"role": row["role"], "content": row["content"]} for row in rows]


def clear_history(user_id: int):
    with get_connection() as conn:
        conn.execute("DELETE FROM messages WHERE user_id = ?", (user_id,))


def ban_user(user_id: int):
    with get_connection() as conn:
        conn.execute("""
            INSERT OR IGNORE INTO banned_users (user_id)
            VALUES (?)
        """, (user_id,))


def unban_user(user_id: int):
    with get_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM banned_users WHERE user_id = ?", (user_id,)
        )
        return cursor.rowcount > 0


def is_banned(user_id: int) -> bool:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM banned_users WHERE user_id = ?", (user_id,)
        ).fetchone()
    return row is not None


def get_user_count():
    with get_connection() as conn:
        result = conn.execute("SELECT COUNT(*) AS total FROM users").fetchone()
    return result["total"]


def get_message_count():
    with get_connection() as conn:
        result = conn.execute("SELECT COUNT(*) AS total FROM messages").fetchone()
    return result["total"]
