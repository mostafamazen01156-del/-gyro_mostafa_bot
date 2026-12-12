
from telegram import Update
from telegram.ext import ContextTypes

from config import ADMIN_IDS
from database import get_user_count, get_message_count


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


async def admin_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if update.effective_user is None:
        return

    if not is_admin(update.effective_user.id):
        await update.effective_message.reply_text(
            "ليس لديك صلاحية استخدام أوامر الإدارة."
        )
        return

    await update.effective_message.reply_text(
        "👑 لوحة إدارة MOSTAFA AI\n\n"
        "/stats - إحصائيات البوت\n"
        "/ban USER_ID - حظر مستخدم\n"
        "/unban USER_ID - فك حظر مستخدم\n"
        "/admin - عرض لوحة الإدارة"
    )


async def stats_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if update.effective_user is None:
        return

    if not is_admin(update.effective_user.id):
        await update.effective_message.reply_text(
            "ليس لديك صلاحية."
        )
        return

    users = get_user_count()
    messages = get_message_count()

    await update.effective_message.reply_text(
        "📊 إحصائيات MOSTAFA AI\n\n"
        f"👥 عدد المستخدمين المسجلين: {users}\n"
        f"💬 عدد الرسائل المحفوظة: {messages}"
    )


async def ban_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if update.effective_user is None:
        return

    if not is_admin(update.effective_user.id):
        await update.effective_message.reply_text(
            "ليس لديك صلاحية."
        )
        return

    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text(
            "الاستخدام الصحيح:\n/ban USER_ID"
        )
        return

    target_id = int(context.args[0])

    if target_id in ADMIN_IDS:
        await update.effective_message.reply_text(
            "لا يمكن حظر أحد المالكين."
        )
        return

    await context.application.bot_data.setdefault(
        "banned_users", set()
    ).add(target_id)

    await update.effective_message.reply_text(
        f"تم حظر المستخدم {target_id} خلال تشغيل البوت."
    )


async def unban_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if update.effective_user is None:
        return

    if not is_admin(update.effective_user.id):
        await update.effective_message.reply_text(
            "ليس لديك صلاحية."
        )
        return

    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text(
            "الاستخدام الصحيح:\n/unban USER_ID"
        )
        return

    target_id = int(context.args[0])

    banned_users = context.application.bot_data.setdefault(
        "banned_users", set()
    )

    if target_id not in banned_users:
        await update.effective_message.reply_text(
            "هذا المستخدم غير موجود في قائمة الحظر."
        )
        return

    banned_users.remove(target_id)

    await update.effective_message.reply_text(
        f"تم فك حظر المستخدم {target_id}."
    )
