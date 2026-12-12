
import logging

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

from config import BOT_TOKEN
from ai_engine import ask_ai
from database import init_db, get_history, save_message
from admin import is_admin, admin_command

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger("MOSTAFA_AI")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 أهلاً بك في MOSTAFA AI!\n\n"
        "أنا مساعدك الذكي للبرمجة والأسئلة العامة.\n"
        "أرسل سؤالك للبدء.\n\n"
        "/help - المساعدة\n"
        "/reset - مسح الذاكرة"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📚 أوامر MOSTAFA AI:\n"
        "/start - البداية\n"
        "/help - المساعدة\n"
        "/reset - مسح الذاكرة\n"
        "/admin - إدارة المالك"
    )


async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from database import clear_history

    clear_history(update.effective_user.id)
    await update.message.reply_text("🧠 تم مسح ذاكرتك.")


async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ هذا الأمر للمالك فقط.")
        return

    await admin_command(update, context)


async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    question = update.message.text

    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id,
        action="typing",
    )

    try:
        history = get_history(user_id)
        answer = await ask_ai(question, history)

        if not answer:
            answer = "لم أتمكن من إنشاء رد. حاول مرة أخرى."

        save_message(user_id, "user", question)
        save_message(user_id, "assistant", answer)

        for start_index in range(0, len(answer), 4000):
            await update.message.reply_text(
                answer[start_index:start_index + 4000]
            )

    except Exception:
        logger.exception("Message processing failed")
        await update.message.reply_text(
            "حدث خطأ مؤقت. حاول مرة أخرى لاحقاً."
        )


async def error_handler(update, context):
    logger.error("Telegram update failed", exc_info=context.error)


async def post_init(application):
    init_db()
    logger.info("MOSTAFA AI database initialized")


def main():
    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .build()
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(CommandHandler("admin", admin))

    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, chat)
    )

    app.add_error_handler(error_handler)

    logger.info("MOSTAFA AI starting...")
    app.run_polling()


if __name__ == "__main__":
    main()
