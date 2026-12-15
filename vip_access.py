"""VIP subscription bridge for MOSTAFA AI.

The subscription API is treated as data. Client code returned by /api/client is
sent to the owner as a file for inspection; it is never executed inside the bot.
"""
import asyncio
import io
import logging
import os
import re

import requests
from telegram import Update
from telegram.ext import ContextTypes

from database import get_connection

logger = logging.getLogger("MOSTAFA_AI.vip")
API_BASE = os.getenv("VIP_API_BASE", "http://185.77.96.1:5000").rstrip("/")
REQUEST_TIMEOUT = (5, 20)
MAX_CLIENT_BYTES = 1_000_000
MAX_VIP_USER_ID_LENGTH = 128


def _normalize_vip_user_id(value):
    """Accept only simple IDs safe to place in an HTTP header."""
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        return None
    value = str(value).strip()
    if not value or len(value) > MAX_VIP_USER_ID_LENGTH:
        return None
    if not re.fullmatch(r"[A-Za-z0-9_.:-]+", value):
        return None
    return value


def init_vip_db():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS vip_subscriptions (
                telegram_user_id INTEGER PRIMARY KEY,
                vip_user_id TEXT NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


def get_vip_user_id(telegram_user_id):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT vip_user_id FROM vip_subscriptions WHERE telegram_user_id = ?",
            (telegram_user_id,),
        ).fetchone()
    return row["vip_user_id"] if row else None


def save_vip_user_id(telegram_user_id, vip_user_id):
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO vip_subscriptions (telegram_user_id, vip_user_id)
            VALUES (?, ?)
            ON CONFLICT(telegram_user_id)
            DO UPDATE SET vip_user_id = excluded.vip_user_id,
                          updated_at = CURRENT_TIMESTAMP
        """, (telegram_user_id, str(vip_user_id)))


def _json(response):
    try:
        value = response.json()
        return value if isinstance(value, dict) else {}
    except (ValueError, requests.RequestException):
        return {}


def _check_status(uid):
    try:
        response = requests.get(
            f"{API_BASE}/api/status",
            headers={"X-User-ID": str(uid)},
            timeout=REQUEST_TIMEOUT,
        )
    except requests.RequestException:
        return "network", {}
    data = _json(response)
    if response.status_code != 200 or not data:
        return "invalid", data
    if data.get("is_banned"):
        return "banned", data
    if data.get("expired"):
        return "expired", data
    return "ok", data


def _activate(code):
    try:
        response = requests.post(
            f"{API_BASE}/api/activate",
            json={"code": code},
            timeout=REQUEST_TIMEOUT,
        )
    except requests.RequestException:
        return "network", {}
    return response.status_code, _json(response)


def _fetch_client(uid):
    try:
        response = requests.get(
            f"{API_BASE}/api/client",
            headers={"X-User-ID": str(uid)},
            timeout=(5, 25),
        )
    except requests.RequestException:
        return "network", ""
    if response.status_code != 200 or not response.content:
        return "denied", ""
    if len(response.content) > MAX_CLIENT_BYTES:
        return "too_large", ""
    try:
        client_text = response.content.decode("utf-8")
    except UnicodeDecodeError:
        return "denied", ""
    if not client_text.strip() or "\x00" in client_text:
        return "denied", ""
    return "ok", client_text


async def vip_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user
    if not message or not user:
        return
    uid = get_vip_user_id(user.id)
    if uid:
        state, data = await asyncio.to_thread(_check_status, uid)
        if state == "ok":
            await _send_vip_client(message, uid, data)
            return
        if state == "banned":
            await message.reply_text(
                "🚫 اشتراك CHECKER VIP محظور: "
                + str(data.get("ban_reason") or "راجع الدعم.")
            )
            return
        if state == "network":
            await message.reply_text("❌ تعذر الاتصال بسيرفر VIP. جرّب لاحقًا.")
            return
        await message.reply_text(
            "⚠️ اشتراكك منتهي أو غير صالح. ابعت كود التفعيل الجديد هنا، "
            "أو اكتب /cancel للإلغاء."
        )
    else:
        await message.reply_text(
            "🔐 CHECKER VIP\nابعت كود الاشتراك لتفعيله، أو /cancel للإلغاء."
        )
    context.user_data["vip_activation_pending"] = True


async def vip_cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cancel an in-progress VIP activation flow."""
    message = update.effective_message
    if not message:
        return
    was_pending = bool(context.user_data.pop("vip_activation_pending", None))
    if was_pending:
        await message.reply_text("تم إلغاء تفعيل CHECKER VIP.")
    else:
        await message.reply_text("مفيش عملية تفعيل VIP شغالة حاليًا.")


async def vip_activation_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    message = update.effective_message
    user = update.effective_user
    if not message or not message.text or not user:
        return False
    if not context.user_data.get("vip_activation_pending"):
        return False
    code = message.text.strip()
    if code.casefold() in {"/cancel", "إلغاء", "الغاء"}:
        context.user_data.pop("vip_activation_pending", None)
        await message.reply_text("تم إلغاء تفعيل CHECKER VIP.")
        return True
    if not code or len(code) > 256:
        await message.reply_text("كود التفعيل غير صالح. أعد إرساله أو اكتب /cancel.")
        return True

    status_message = await message.reply_text("⏳ جاري التحقق من كود الاشتراك...")
    status, data = await asyncio.to_thread(_activate, code)
    if status == "network":
        await status_message.edit_text("❌ تعذر الاتصال بسيرفر VIP. حاول مرة أخرى.")
        return True
    uid = _normalize_vip_user_id(data.get("user_id")) if status == 200 else None
    if not uid:
        await status_message.edit_text(
            "❌ كود غير صالح أو مرفوض: "
            + str(data.get("error") or "تحقق من الكود.")[:180]
        )
        return True

    state, status_data = await asyncio.to_thread(_check_status, uid)
    if state != "ok":
        if state == "banned":
            detail = str(status_data.get("ban_reason") or "الحساب محظور.")
        elif state == "expired":
            detail = "الاشتراك منتهي."
        elif state == "network":
            detail = "تعذر التحقق من حالة الاشتراك بعد التفعيل."
        else:
            detail = "السيرفر لم يؤكد صلاحية الاشتراك."
        await status_message.edit_text("⚠️ " + detail)
        return True

    save_vip_user_id(user.id, uid)
    context.user_data.pop("vip_activation_pending", None)
    end = str(data.get("end") or data.get("end_date") or "")[:10]
    await status_message.edit_text(
        "✅ تم تفعيل CHECKER VIP وربطه بحساب تيليجرام الخاص بك."
        + (f"\n📅 تاريخ الانتهاء: {end}" if end else "")
    )
    await _send_vip_client(message, uid, status_data)
    return True


async def _send_vip_client(message, uid, status_data):
    state, client_code = await asyncio.to_thread(_fetch_client, uid)
    if state == "network":
        await message.reply_text("❌ الاشتراك سليم لكن تعذر تحميل ملف العميل من السيرفر.")
        return
    if state != "ok":
        await message.reply_text(
            "⚠️ الاشتراك سليم، لكن السيرفر لم يُرجع ملف العميل صالحًا "
            "(أو أن حجمه أكبر من 1MB)."
        )
        return

    end = str(status_data.get("end") or status_data.get("end_date") or "")[:10]
    caption = "🔐 CHECKER VIP — الاشتراك نشط"
    if end:
        caption += f"\n📅 الانتهاء: {end}"
    caption += (
        "\n📎 أرفقت ملف العميل الذي رجعه السيرفر. لم يتم تشغيل كود السيرفر "
        "داخل عملية البوت حفاظًا على توكناتك وبياناتك."
    )
    file_obj = io.BytesIO(client_code.encode("utf-8"))
    file_obj.name = "checker_vip_client.py"
    await message.reply_document(document=file_obj, caption=caption)


async def vip_status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user
    if not message or not user:
        return
    uid = get_vip_user_id(user.id)
    if not uid:
        await message.reply_text("لا يوجد اشتراك VIP مربوط بحسابك. استخدم /vip للتفعيل.")
        return
    state, data = await asyncio.to_thread(_check_status, uid)
    if state == "ok":
        end = str(data.get("end") or data.get("end_date") or "غير محدد")[:10]
        await message.reply_text(f"✅ اشتراكك نشط.\n📅 الانتهاء: {end}")
    elif state == "banned":
        await message.reply_text("🚫 اشتراكك محظور: " + str(data.get("ban_reason") or ""))
    elif state == "expired":
        await message.reply_text("⌛ اشتراك CHECKER VIP منتهي. استخدم /vip للتجديد.")
    else:
        await message.reply_text("❌ تعذر التحقق من الاشتراك حاليًا.")
