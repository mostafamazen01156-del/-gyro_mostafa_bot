"""Single-username public Instagram profile lookup for MOSTAFA AI.

This module deliberately does not enumerate accounts, test email availability,
or call account-recovery endpoints. It returns only public profile metadata
for a username explicitly supplied by the Telegram user.
"""
import asyncio
import logging
import re
import time

import requests
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

logger = logging.getLogger("MOSTAFA_AI.instagram_public")
USERNAME_RE = re.compile(r"^[A-Za-z0-9._]{1,30}$")
IG_PROFILE_URL = "https://www.instagram.com/api/v1/users/web_profile_info/"
IG_APP_ID = "936619743392459"
USER_COOLDOWN_SECONDS = 15
_last_request = {}


def _fetch_public_profile(username: str) -> dict:
    response = requests.get(
        IG_PROFILE_URL,
        params={"username": username},
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36",
            "X-IG-App-ID": IG_APP_ID,
            "Accept": "*/*",
        },
        timeout=12,
    )
    if response.status_code == 404:
        return {}
    response.raise_for_status()
    payload = response.json()
    return (payload.get("data") or {}).get("user") or {}


async def iginfo_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user
    if not message or not user:
        return

    username = (context.args[0] if context.args else "").strip().lstrip("@")
    if not username or not USERNAME_RE.fullmatch(username):
        await message.reply_text(
            "📸 Instagram Public Info\n\n"
            "استخدم الأمر كده:\n/iginfo username\n"
            "مثال: /iginfo instagram"
        )
        return

    now = time.monotonic()
    last = _last_request.get(user.id, 0)
    remaining = USER_COOLDOWN_SECONDS - (now - last)
    if remaining > 0:
        await message.reply_text(f"استنى {int(remaining) + 1} ثانية قبل طلب تاني.")
        return
    _last_request[user.id] = now

    status = await message.reply_text("🔎 جاري جلب المعلومات العامة للحساب...")
    try:
        profile = await asyncio.to_thread(_fetch_public_profile, username)
    except requests.RequestException:
        logger.info("Instagram public profile request failed for %s", username)
        await status.edit_text(
            "تعذر الوصول إلى معلومات Instagram حاليًا. قد تكون الخدمة قيّدت الطلب؛ جرّب لاحقًا."
        )
        return
    except (ValueError, TypeError):
        await status.edit_text("وصل رد غير مفهوم من Instagram. جرّب لاحقًا.")
        return

    if not profile:
        await status.edit_text("لم أجد حسابًا عامًا بهذا الاسم، أو أن Instagram لم يُرجع بياناته.")
        return

    followers = (profile.get("edge_followed_by") or {}).get("count", "غير متاح")
    following = (profile.get("edge_follow") or {}).get("count", "غير متاح")
    posts = (profile.get("edge_owner_to_timeline_media") or {}).get("count", "غير متاح")
    full_name = profile.get("full_name") or "غير متاح"
    verified = "نعم" if profile.get("is_verified") else "لا"
    private = "نعم" if profile.get("is_private") else "لا"
    category = profile.get("category_name") or "غير متاح"

    result = (
        "📸 INSTAGRAM PUBLIC PROFILE\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"الاسم: {full_name}\n"
        f"المستخدم: @{profile.get('username') or username}\n"
        f"المتابعون: {followers}\n"
        f"يتابع: {following}\n"
        f"المنشورات: {posts}\n"
        f"موثّق: {verified}\n"
        f"خاص: {private}\n"
        f"التصنيف: {category}\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "المعلومات عامة فقط؛ لا يتم فحص البريد أو استرداد الحسابات."
    )
    await status.edit_text(result)


def register_instagram_public(application: Application) -> None:
    application.add_handler(CommandHandler("iginfo", iginfo_command))
