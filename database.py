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
        conn.execute("""
            CREATE TABLE IF NOT EXISTS request_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                model TEXT NOT NULL,
                latency_seconds REAL NOT NULL DEFAULT 0,
                success INTEGER NOT NULL DEFAULT 1,
                prompt_tokens INTEGER NOT NULL DEFAULT 0,
                completion_tokens INTEGER NOT NULL DEFAULT 0,
                total_tokens INTEGER NOT NULL DEFAULT 0,
                cost REAL NOT NULL DEFAULT 0,
                error_type TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_request_logs_created ON request_logs(created_at)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_request_logs_user ON request_logs(user_id)")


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



def record_ai_request(
    user_id: int | None,
    model: str,
    latency_seconds: float,
    success: bool,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    total_tokens: int = 0,
    cost: float = 0.0,
    error_type: str | None = None,
):
    """Persist operational metrics without storing prompts, answers, or secrets."""
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO request_logs (
                user_id, model, latency_seconds, success,
                prompt_tokens, completion_tokens, total_tokens, cost, error_type
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id, str(model or "unknown")[:200],
            max(0.0, float(latency_seconds)), int(bool(success)),
            max(0, int(prompt_tokens)), max(0, int(completion_tokens)),
            max(0, int(total_tokens)), max(0.0, float(cost)),
            str(error_type)[:200] if error_type else None,
        ))


def get_stats_snapshot():
    with get_connection() as conn:
        users = conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
        banned = conn.execute("SELECT COUNT(*) AS n FROM banned_users").fetchone()["n"]
        messages = conn.execute("SELECT COUNT(*) AS n FROM messages").fetchone()["n"]
        totals = conn.execute("""
            SELECT COUNT(*) AS requests,
                   COALESCE(SUM(success), 0) AS successful,
                   COALESCE(SUM(CASE WHEN success = 0 THEN 1 ELSE 0 END), 0) AS failed,
                   COALESCE(SUM(prompt_tokens), 0) AS prompt_tokens,
                   COALESCE(SUM(completion_tokens), 0) AS completion_tokens,
                   COALESCE(SUM(total_tokens), 0) AS total_tokens,
                   COALESCE(SUM(cost), 0) AS cost,
                   COALESCE(AVG(latency_seconds), 0) AS avg_latency
            FROM request_logs
        """).fetchone()
        day = conn.execute("""
            SELECT COUNT(*) AS requests,
                   COALESCE(SUM(total_tokens), 0) AS tokens,
                   COALESCE(SUM(cost), 0) AS cost
            FROM request_logs
            WHERE created_at >= datetime('now', '-1 day')
        """).fetchone()
        models = conn.execute("""
            SELECT model, COUNT(*) AS requests,
                   COALESCE(SUM(total_tokens), 0) AS tokens
            FROM request_logs
            GROUP BY model ORDER BY requests DESC LIMIT 5
        """).fetchall()
        recent_errors = conn.execute("""
            SELECT error_type, COUNT(*) AS n
            FROM request_logs
            WHERE success = 0 AND created_at >= datetime('now', '-1 day')
            GROUP BY error_type ORDER BY n DESC LIMIT 5
        """).fetchall()
    return {
        "users": users, "banned": banned, "messages": messages,
        "requests": totals["requests"], "successful": totals["successful"],
        "failed": totals["failed"], "prompt_tokens": totals["prompt_tokens"],
        "completion_tokens": totals["completion_tokens"],
        "total_tokens": totals["total_tokens"], "cost": totals["cost"],
        "avg_latency": totals["avg_latency"],
        "day_requests": day["requests"], "day_tokens": day["tokens"],
        "day_cost": day["cost"],
        "models": [dict(row) for row in models],
        "recent_errors": [dict(row) for row in recent_errors],
    }
