import os


def get_required_env(name: str) -> str:
    value = os.getenv(name)
    if not value or not value.strip():
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value.strip()


def get_int_env(name: str, default: int, minimum: int = 1) -> int:
    raw = os.getenv(name, str(default)).strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be an integer.") from exc
    if value < minimum:
        raise RuntimeError(f"{name} must be at least {minimum}.")
    return value


def get_float_env(name: str, default: float, minimum: float = 1.0) -> float:
    raw = os.getenv(name, str(default)).strip()
    try:
        value = float(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be a number.") from exc
    if value < minimum:
        raise RuntimeError(f"{name} must be at least {minimum}.")
    return value


BOT_TOKEN = get_required_env("BOT_TOKEN")
OPENROUTER_API_KEY = get_required_env("OPENROUTER_API_KEY")

ADMIN_IDS_RAW = os.getenv("ADMIN_IDS", "")
ADMIN_IDS = {
    int(user_id.strip())
    for user_id in ADMIN_IDS_RAW.split(",")
    if user_id.strip().isdigit()
}

DATABASE_PATH = os.getenv("DATABASE_PATH", "mostafa_ai.db")

# Use OpenRouter's free model router by default. Hosting variables can override it.
AI_MODEL = os.getenv("AI_MODEL", "openrouter/free").strip()
AI_CODE_MODEL = os.getenv("AI_CODE_MODEL", "openrouter/free").strip()
AI_REASONING_EFFORT = os.getenv("AI_REASONING_EFFORT", "high").strip().lower()
if AI_REASONING_EFFORT not in {"low", "medium", "high", "max"}:
    raise RuntimeError("AI_REASONING_EFFORT must be low, medium, high, or max.")

# Persistent conversation context is stored by database.py in SQLite.
MAX_HISTORY_MESSAGES = get_int_env("MAX_HISTORY_MESSAGES", 20)
MAX_MESSAGE_LENGTH = get_int_env("MAX_MESSAGE_LENGTH", 10000)
MAX_OUTPUT_TOKENS = get_int_env("MAX_OUTPUT_TOKENS", 8000)
MAX_CONTEXT_CHARS = get_int_env("MAX_CONTEXT_CHARS", 60000)
AI_TIMEOUT_SECONDS = get_float_env("AI_TIMEOUT_SECONDS", 90.0)

# Optional specialist, media, retrieval, and orchestration settings.
AI_REASONING_MODEL = os.getenv("AI_REASONING_MODEL", "").strip()
AI_REVIEWER_MODEL = os.getenv("AI_REVIEWER_MODEL", "").strip()
AI_VISION_MODEL = os.getenv("AI_VISION_MODEL", AI_MODEL).strip()
AI_MULTI_AGENT_ENABLED = os.getenv("AI_MULTI_AGENT_ENABLED", "true").strip().lower() in {"1", "true", "yes", "on"}
TRANSCRIPTION_MODEL = os.getenv("TRANSCRIPTION_MODEL", "gpt-4o-mini-transcribe").strip()
