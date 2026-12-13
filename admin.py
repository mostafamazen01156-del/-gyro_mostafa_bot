from telegram import Update
from telegram.ext import ContextTypes

from config import ADMIN_IDS
from database import (
    ban_user,
    get_message_count,
    get_user_count,
    get_stats_snapshot,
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

    s = get_stats_snapshot()
    success_rate = (s["successful"] / s["requests"] * 100) if s["requests"] else 0.0
    model_lines = "\\n".join(
        f"• {item['model']}: {item['requests']} طلب / {item['tokens']} توكن"
        for item in s["models"]
    ) or "• لا توجد بيانات بعد"
    error_lines = "\\n".join(
        f"• {item['error_type'] or 'unknown'}: {item['n']}"
        for item in s["recent_errors"]
    ) or "• لا توجد أخطاء مسجلة خلال آخر 24 ساعة"
    report = (
        "📊 لوحة إحصائيات MOSTAFA AI\\n"
        "━━━━━━━━━━━━━━━━━━\\n"
        f"👥 المستخدمون: {s['users']} | 🚫 المحظورون: {s['banned']}\\n"
        f"💬 الرسائل المحفوظة: {s['messages']}\\n\\n"
        "🤖 طلبات الذكاء الاصطناعي\\n"
        f"📨 الإجمالي: {s['requests']} | ✅ ناجحة: {s['successful']} | ❌ فاشلة: {s['failed']}\\n"
        f"📈 نسبة النجاح: {success_rate:.1f}%\\n"
        f"⏱ متوسط زمن الرد: {s['avg_latency']:.2f} ثانية\\n\\n"
        "📆 آخر 24 ساعة\\n"
        f"📨 الطلبات: {s['day_requests']}\\n"
        f"🔤 التوكنز: {s['day_tokens']:,}\\n"
        f"💵 التكلفة المبلغ عنها من المزود: ${s['day_cost']:.6f}\\n\\n"
        "📚 استهلاك التوكنز التراكمي\\n"
        f"📥 إدخال: {s['prompt_tokens']:,} | 📤 إخراج: {s['completion_tokens']:,}\\n"
        f"🔢 الإجمالي: {s['total_tokens']:,}\\n"
        f"💵 التكلفة التراكمية المبلغ عنها: ${s['cost']:.6f}\\n\\n"
        f"🧠 الموديلات\\n{model_lines}\\n\\n"
        f"⚠️ أخطاء آخر 24 ساعة\\n{error_lines}\\n"
        "━━━━━━━━━━━━━━━━━━\\n"
        "ملاحظة: التكلفة صفر إذا لم يرسل المزود بيانات تكلفة؛ راجع لوحة OpenRouter للتأكيد."
    )
    await message.reply_text(report)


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
