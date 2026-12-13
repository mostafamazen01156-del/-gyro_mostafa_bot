import asyncio
import logging
import time
from urllib.parse import urlparse

from telegram import Update
from telegram.ext import (
    Application,
    ApplicationHandlerStop,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from config import BOT_TOKEN, MAX_MESSAGE_LENGTH
from ai_engine import ask_ai
from database import (
    clear_history,
    get_history,
    init_db,
    is_banned,
    register_user,
    save_message,
)
from admin import (
    admin_command,
    ban_command,
    is_admin,
    stats_command,
    unban_command,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("MOSTAFA_AI")

# Keep each user's messages in order while allowing different users
# to be processed concurrently.
_user_locks = {}


def get_user_lock(user_id: int) -> asyncio.Lock:
    lock = _user_locks.get(user_id)
    if lock is None:
        lock = asyncio.Lock()
        _user_locks[user_id] = lock
    return lock


async def typing_indicator(context: ContextTypes.DEFAULT_TYPE, chat_id: int, stop_event: asyncio.Event):
    while not stop_event.is_set():
        try:
            await context.bot.send_chat_action(chat_id=chat_id, action="typing")
        except Exception:
            logger.warning("Could not send typing indicator", exc_info=True)

        try:
            await asyncio.wait_for(stop_event.wait(), timeout=4)
        except asyncio.TimeoutError:
            pass


async def user_guard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.effective_message
    if not user or not message:
        return

    register_user(user.id)

    if not is_admin(user.id) and is_banned(user.id):
        await message.reply_text("⛔ حسابك محظور من استخدام هذا البوت.")
        raise ApplicationHandlerStop


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    if message:
        await message.reply_text(
            "🤖 أهلاً بك في MOSTAFA AI!\n\n"
            "اسألني عن أي موضوع: علوم، طب، قانون، تاريخ، سياسة، برمجة، تقنية، أو أي حاجة تانية.\n"
            "أرسل سؤالك للبدء.\n\n"
            "/help - المساعدة\n"
            "/reset - مسح الذاكرة"
        )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    if message:
        await message.reply_text(
            "📚 أوامر MOSTAFA AI:\n"
            "/start - البداية\n"
            "/help - المساعدة\n"
            "/reset - مسح الذاكرة\n"
            "/tiktok LINK - فحص رابط فيديو تيك توك\n"
            "/admin - لوحة المالك\n"
            "/stats - الإحصائيات (للمالك فقط)\n"
            "/ban USER_ID - حظر مستخدم (للمالك فقط)\n"
            "/unban USER_ID - فك الحظر (للمالك فقط)"
        )


async def tiktok_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    if not message:
        return

    if not context.args:
        await message.reply_text(
            "🎬 ابعت رابط الفيديو بالشكل ده:\\n"
            "/tiktok https://www.tiktok.com/@username/video/1234567890\\n\\n"
            "الأمر بيفحص الرابط فقط، ومش بيشتري مشاهدات أو ينفّذ طلبات مدفوعة."
        )
        return

    link = context.args[0].strip()
    try:
        parsed = urlparse(link)
        hostname = (parsed.hostname or "").lower()
        valid_host = hostname == "tiktok.com" or hostname.endswith(".tiktok.com")
        valid_path = "/video/" in parsed.path or hostname in {"vm.tiktok.com", "vt.tiktok.com"}
        if parsed.scheme not in {"http", "https"} or not valid_host or not valid_path:
            raise ValueError("invalid TikTok URL")
    except ValueError:
        await message.reply_text("❌ الرابط مش ظاهر إنه رابط فيديو تيك توك صحيح. راجع الرابط وجرب تاني.")
        return

    await message.reply_text(
        "✅ رابط تيك توك اتفحص شكليًا بنجاح.\\n\\n"
        "ملاحظة: ده مش تأكيد إن الفيديو متاح أو إن عليه حملة ترويج. "
        "للترويج المدفوع استخدم أداة Promote الرسمية داخل TikTok."
    )


async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.effective_message
    if not user or not message:
        return

    async with get_user_lock(user.id):
        clear_history(user.id)
    await message.reply_text("🧠 تم مسح ذاكرتك.")


async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.effective_message
    chat_obj = update.effective_chat
    if not user or not message or not message.text or not chat_obj:
        return

    question = message.text.strip()
    if len(question) > MAX_MESSAGE_LENGTH:
        await message.reply_text(
            f"رسالتك طويلة جداً. الحد الأقصى {MAX_MESSAGE_LENGTH} حرف."
        )
        return

    async with get_user_lock(user.id):
        stop_typing = asyncio.Event()
        typing_task = asyncio.create_task(
            typing_indicator(context, chat_obj.id, stop_typing)
        )

        draft = None
        try:
            history = get_history(user.id)
            draft = await message.reply_text("🧠 بفكر في سؤالك...")
            streamed_text = ""
            last_edit = 0.0

            async def show_streamed_text(delta: str):
                nonlocal streamed_text, last_edit
                streamed_text += delta
                now = time.monotonic()
                if now - last_edit >= 1.2 and len(streamed_text) <= 3900:
                    try:
                        await draft.edit_text(streamed_text + " ▌")
                        last_edit = now
                    except Exception:
                        logger.debug("Telegram streaming edit skipped", exc_info=True)

            answer = await ask_ai(question, history, on_delta=show_streamed_text)
            if not answer:
                answer = "لم أتمكن من إنشاء رد. حاول مرة أخرى."

            save_message(user.id, "user", question)
            save_message(user.id, "assistant", answer)

            if len(answer) <= 3900:
                await draft.edit_text(answer)
            else:
                await draft.edit_text(answer[:3900])
                for start_index in range(3900, len(answer), 3900):
                    await message.reply_text(answer[start_index:start_index + 3900])

        except Exception:
            logger.exception("Message processing failed")
            await message.reply_text(
                "حدث خطأ مؤقت. حاول مرة أخرى لاحقاً."
            )
        finally:
            stop_typing.set()
            typing_task.cancel()
            try:
                await typing_task
            except asyncio.CancelledError:
                pass


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    logger.error("Telegram update failed", exc_info=context.error)


async def post_init(application: Application):
    init_db()
    logger.info("MOSTAFA AI database initialized")


def main():
    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .concurrent_updates(16)
        .connection_pool_size(20)
        .pool_timeout(30)
        .build()
    )

    app.add_handler(MessageHandler(filters.ALL, user_guard), group=-1)

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(CommandHandler("tiktok", tiktok_command))
    app.add_handler(CommandHandler("admin", admin_command))
    app.add_handler(CommandHandler("stats", stats_command))
    app.add_handler(CommandHandler("ban", ban_command))
    app.add_handler(CommandHandler("unban", unban_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat))

    app.add_error_handler(error_handler)

    logger.info("MOSTAFA AI starting...")
    app.run_polling()


if __name__ == "__main__":
    main()
