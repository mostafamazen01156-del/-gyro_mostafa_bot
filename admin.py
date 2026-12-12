from telegram import Update
from telegram.ext import ContextTypes

from config import ADMIN_IDS
from database import (
    ban_user,
    get_message_count,
    get_user_count,
    is_banned,
    unban_user,
)


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user
    if not message or not user:
        return

    if not is_admin(user.id):
        await message.reply_text("ليس لديك صلاحية الإدارة.")
        return

    await message.reply_text(
        "👑 لوحة إدارة MOSTAFA AI\n\n"
        "/stats - الإحصائيات\n"
        "/ban USER_ID - حظر مستخدم بشكل دائم\n"
        "/unban USER_ID - فك الحظر"
    )


async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user
    if not message or not user:
        return

    if not is_admin(user.id):
        await message.reply_text("ليس لديك صلاحية.")
        return

    await message.reply_text(
        "📊 إحصائيات البوت\n\n"
        f"👥 المستخدمون المسجلون: {get_user_count()}\n"
        f"💬 الرسائل المحفوظة: {get_message_count()}"
    )


def _target_user_id(context: ContextTypes.DEFAULT_TYPE):
    if not context.args or not context.args[0].isdigit():
        return None
    target_id = int(context.args[0])
    return target_id if target_id > 0 else None


async def ban_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user
    if not message or not user:
        return

    if not is_admin(user.id):
        await message.reply_text("ليس لديك صلاحية.")
        return

    target_id = _target_user_id(context)
    if target_id is None:
        await message.reply_text("الاستخدام: /ban USER_ID")
        return

    if target_id in ADMIN_IDS:
        await message.reply_text("لا يمكن حظر حساب إداري.")
        return

    if is_banned(target_id):
        await message.reply_text("هذا المستخدم محظور بالفعل.")
        return

    ban_user(target_id)
    await message.reply_text(f"تم حظر المستخدم {target_id} بشكل دائم.")


async def unban_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user
    if not message or not user:
        return

    if not is_admin(user.id):
        await message.reply_text("ليس لديك صلاحية.")
        return

    target_id = _target_user_id(context)
    if target_id is None:
        await message.reply_text("الاستخدام: /unban USER_ID")
        return

    if not unban_user(target_id):
        await message.reply_text("هذا المستخدم غير محظور.")
        return

    await message.reply_text(f"تم فك الحظر عن المستخدم {target_id}.")
