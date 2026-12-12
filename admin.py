
from telegram import Update
from telegram.ext import ContextTypes

from config import ADMIN_IDS
from database import get_user_count, get_message_count


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_user or not update.effective_message:
        return

    if not is_admin(update.effective_user.id):
        await update.effective_message.reply_text("ليس لديك صلاحية الإدارة.")
        return

    await update.effective_message.reply_text(
        "👑 لوحة إدارة MOSTAFA AI\n\n"
        "/stats - الإحصائيات\n"
        "/ban USER_ID - حظر مستخدم\n"
        "/unban USER_ID - فك الحظر"
    )


async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_user or not update.effective_message:
        return

    if not is_admin(update.effective_user.id):
        await update.effective_message.reply_text("ليس لديك صلاحية.")
        return

    await update.effective_message.reply_text(
        "📊 إحصائيات البوت\n\n"
        f"👥 المستخدمون: {get_user_count()}\n"
        f"💬 الرسائل: {get_message_count()}"
    )


async def ban_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_user or not update.effective_message:
        return

    if not is_admin(update.effective_user.id):
        await update.effective_message.reply_text("ليس لديك صلاحية.")
        return

    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("الاستخدام: /ban USER_ID")
        return

    target_id = int(context.args[0])

    if target_id in ADMIN_IDS:
        await update.effective_message.reply_text("لا يمكن حظر مالك البوت.")
        return

    banned = context.application.bot_data.setdefault("banned_users", set())
    banned.add(target_id)

    await update.effective_message.reply_text(
        f"تم حظر المستخدم {target_id} مؤقتاً."
    )


async def unban_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_user or not update.effective_message:
        return

    if not is_admin(update.effective_user.id):
        await update.effective_message.reply_text("ليس لديك صلاحية.")
        return

    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("الاستخدام: /unban USER_ID")
        return

    target_id = int(context.args[0])
    banned = context.application.bot_data.setdefault("banned_users", set())

    if target_id not in banned:
        await update.effective_message.reply_text("المستخدم غير محظور.")
        return

    banned.remove(target_id)

    await update.effective_message.reply_text(
        f"تم فك حظر المستخدم {target_id}."
    )
