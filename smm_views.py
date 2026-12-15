"""طلب مشاهدات انستجرام عن طريق لوحة SMM.
الاستخدام في bot.py:
    from smm_views import register
    register(application)
متغيرات البيئة على Railway:
    SMM_API_KEY مفتاح اللوحة
    OWNER_ID ايدي تليجرام بتاعك (الأمر ليك انت بس)
"""
import asyncio
import os
import re
import requests
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

API_URL = "https://kd1s.com/api/v2"
SERVICE_ID = 17337
QUANTITIES = [100, 500, 1000, 5000]
LINK_RE = re.compile(r"^https?://(www\.)?instagram\.com/\S+$", re.IGNORECASE)

CHOOSE_QTY, ASK_LINK, CONFIRM = range(3)


def _is_owner(update: Update) -> bool:
    owner = os.environ.get("OWNER_ID", "").strip()
    user = update.effective_user
    return bool(owner) and user is not None and str(user.id) == owner


def _post_order(link: str, quantity: int) -> dict:
    key = os.environ["SMM_API_KEY"].strip().strip("'\"")
    data = {
        "key": key,
        "action": "add",
        "service": SERVICE_ID,
        "link": link,
        "quantity": quantity,
    }
    response = requests.post(
        API_URL,
        data=data,
        headers={"User-Agent": "Mozilla/5.0 (compatible; MostafaBot/1.0)"},
        timeout=30,
    )
    try:
        result = response.json()
    except ValueError:
        body = (response.text or "").strip().replace("\n", " ")[:200]
        result = {"error": f"HTTP {response.status_code}: {body}"}
    if isinstance(result, dict) and "error" in result:
        result["key_length"] = len(key)  # طول المفتاح بس، مش قيمته
    return result


def _qty_keyboard() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(f"{q}", callback_data=f"qty:{q}") for q in QUANTITIES[:2]],
        [InlineKeyboardButton(f"{q}", callback_data=f"qty:{q}") for q in QUANTITIES[2:]],
        [InlineKeyboardButton("إلغاء", callback_data="cancel")],
    ]
    return InlineKeyboardMarkup(rows)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_owner(update):
        return ConversationHandler.END
    context.user_data.clear()
    await update.message.reply_text(
        "اختار كمية المشاهدات (أو ابعت رقم):", reply_markup=_qty_keyboard()
    )
    return CHOOSE_QTY


async def pick_qty_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["quantity"] = int(query.data.split(":")[1])
    await query.edit_message_text(
        f"الكمية: {context.user_data['quantity']}\nابعت رابط الريلز:"
    )
    return ASK_LINK


async def pick_qty_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    if not text.isdigit() or int(text) <= 0:
        await update.message.reply_text("ابعت رقم صحيح أو اختار من الأزرار.")
        return CHOOSE_QTY
    context.user_data["quantity"] = int(text)
    await update.message.reply_text(f"الكمية: {text}\nابعت رابط الريلز:")
    return ASK_LINK


async def get_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    link = (update.message.text or "").strip()
    if not LINK_RE.match(link):
        await update.message.reply_text("الرابط مش صحيح. ابعت رابط انستجرام كامل.")
        return ASK_LINK
    context.user_data["link"] = link
    keyboard = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("تأكيد الطلب", callback_data="confirm"),
                InlineKeyboardButton("إلغاء", callback_data="cancel"),
            ]
        ]
    )
    await update.message.reply_text(
        f"الطلب:\nالخدمة: مشاهدات انستجرام\nالكمية: {context.user_data['quantity']}\n"
        f"الرابط: {link}\n\nأأكد؟",
        reply_markup=keyboard,
        disable_web_page_preview=True,
    )
    return CONFIRM


async def confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    link = context.user_data.get("link")
    quantity = context.user_data.get("quantity")
    if not link or not quantity:
        await query.edit_message_text("الطلب ناقص، ابدأ من /views.")
        return ConversationHandler.END
    try:
        result = await asyncio.to_thread(_post_order, link, quantity)
    except Exception as exc:  # noqa: BLE001
        await query.edit_message_text(f"فشل الاتصال باللوحة: {exc}")
        return ConversationHandler.END
    if "order" in result:
        await query.edit_message_text(f"تم الطلب. رقم الأوردر: {result['order']}")
    else:
        await query.edit_message_text(f"اللوحة رفضت الطلب: {result}")
    context.user_data.clear()
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text("اتلغى.")
    elif update.message:
        await update.message.reply_text("اتلغى.")
    return ConversationHandler.END


def register(application: Application) -> None:
    from terminal_suite import register_terminal_suite
    register_terminal_suite(application)
    handler = ConversationHandler(
        entry_points=[CommandHandler("views", start)],
        states={
            CHOOSE_QTY: [
                CallbackQueryHandler(pick_qty_button, pattern=r"^qty:\d+$"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, pick_qty_text),
            ],
            ASK_LINK: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_link)],
            CONFIRM: [CallbackQueryHandler(confirm, pattern=r"^confirm$")],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
            CallbackQueryHandler(cancel, pattern=r"^cancel$"),
        ],
    )
    application.add_handler(handler)

