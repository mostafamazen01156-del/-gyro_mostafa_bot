
import os


def get_required_env(name: str) -> str:
    value = os.getenv(name)

    if not value or not value.strip():
        raise RuntimeError(
            f"Missing required environment variable: {name}"
        )

    return value.strip()


BOT_TOKEN = get_required_env("BOT_TOKEN")

OPENROUTER_API_KEY = get_required_env("OPENROUTER_API_KEY")

ADMIN_IDS_RAW = os.getenv("ADMIN_IDS", "")

ADMIN_IDS = {
    int(user_id.strip())
    for user_id in ADMIN_IDS_RAW.split(",")
    if user_id.strip().isdigit()
}

DATABASE_PATH = os.getenv(
    "DATABASE_PATH",
    "mostafa_ai.db"
)

# Pinned to the verified free NVIDIA endpoint; this intentionally overrides any old Railway AI_MODEL value.
AI_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"

MAX_HISTORY_MESSAGES = 6

MAX_MESSAGE_LENGTH = 4000
