import base64
import hashlib
import json
import uuid
from datetime import datetime, timezone

from telegram import Update
from telegram.ext import ContextTypes

MAX_INPUT = 6000
TELEGRAM_CHUNK = 3900


async def _reply_chunks(message, text: str):
    for offset in range(0, len(text), TELEGRAM_CHUNK):
        await message.reply_text(text[offset:offset + TELEGRAM_CHUNK])


def _get_text(context: ContextTypes.DEFAULT_TYPE) -> str:
    return " ".join(context.args).strip()


async def json_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    raw = _get_text(context)
    if not message:
        return
    if not raw:
        await message.reply_text('الاستخدام: /json {"name":"MOSTAFA AI","active":true}')
        return
    if len(raw) > MAX_INPUT:
        await message.reply_text("المدخل طويل جدًا. الحد الأقصى 6000 حرف.")
        return
    try:
        parsed = json.loads(raw)
        formatted = json.dumps(parsed, ensure_ascii=False, indent=2, sort_keys=True)
    except (json.JSONDecodeError, TypeError, ValueError) as exc:
        await message.reply_text(f"JSON غير صالح: {exc}")
        return
    await _reply_chunks(message, formatted)


async def base64_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    if not message:
        return
    if len(context.args) < 2:
        await message.reply_text("الاستخدام: /b64 encode TEXT أو /b64 decode BASE64")
        return
    mode = context.args[0].lower()
    raw = " ".join(context.args[1:])
    if len(raw) > MAX_INPUT:
        await message.reply_text("المدخل طويل جدًا. الحد الأقصى 6000 حرف.")
        return
    try:
        if mode == "encode":
            result = base64.b64encode(raw.encode("utf-8")).decode("ascii")
        elif mode == "decode":
            decoded = base64.b64decode(raw.encode("ascii"), validate=True)
            result = decoded.decode("utf-8")
        else:
            await message.reply_text("حدد encode أو decode.")
            return
    except (UnicodeError, ValueError) as exc:
        await message.reply_text(f"تعذر التحويل: {exc}")
        return
    await _reply_chunks(message, result)


async def uuid_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    if message:
        await message.reply_text(str(uuid.uuid4()))


async def hash_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    raw = _get_text(context)
    if not message:
        return
    if not raw:
        await message.reply_text("الاستخدام: /hash النص المراد حساب بصمته")
        return
    if len(raw) > MAX_INPUT:
        await message.reply_text("المدخل طويل جدًا. الحد الأقصى 6000 حرف.")
        return
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    await message.reply_text(f"SHA-256:\n{digest}")


async def timestamp_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    if not message:
        return
    if len(context.args) != 1:
        await message.reply_text("الاستخدام: /timestamp 1735689600")
        return
    try:
        value = int(context.args[0])
        converted = datetime.fromtimestamp(value, tz=timezone.utc)
    except (ValueError, OverflowError, OSError):
        await message.reply_text("أرسل Unix timestamp صحيحًا ضمن النطاق المدعوم.")
        return
    await message.reply_text(
        "UTC: " + converted.isoformat().replace("+00:00", "Z")
    )
