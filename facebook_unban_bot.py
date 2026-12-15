import logging
import requests
import time
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
# By SaN @ii00hh

def clear_screen():
    if os.name == 'nt':
        os.system('cls')
    else:
        os.system('clear')

for i in range(5, 0, -1):
    print(f"Loading... {i}")
    time.sleep(1)
    clear_screen()

print("start")
time.sleep(1)
clear_screen()

def get_bot_token():
    token = input("توكن : ").strip()
    return token

TOKEN = get_bot_token()

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

WELCOME_TEXT = """⥃ مرحبا بك في بوت فك باند انستا ♯
♯ By SaN⥃
# By SaN @ii00hh"""

def main_menu():
    buttons = [[InlineKeyboardButton(text='⛧ فك حساب ⛧', callback_data='start')]]
    return InlineKeyboardMarkup(buttons)

async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.chat_id
    await update.message.reply_text(WELCOME_TEXT.format(user_id=user_id), reply_markup=main_menu())

async def start_button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.callback_query.answer()
    await update.callback_query.message.reply_text("• ارسل اسم حساب:")
    context.user_data["step"] = "name"

async def handle_user_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    step = context.user_data.get("step", "")
    text = update.message.text

    if step == "name":
        context.user_data["name"] = text
        context.user_data["step"] = "username"
        await update.message.reply_text("• ارسل يوزر حساب :")
    elif step == "username":
        context.user_data["username"] = text
        context.user_data["step"] = "email"
        await update.message.reply_text("• ارسل ايميل الحساب :")
    elif step == "email":
        context.user_data["email"] = text
        await update.message.reply_text("⏳ جارٍ فك باند...")
        await send_unban_request(update, context)

async def send_unban_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    url = "https://www.facebook.com/ajax/help/contact/submit/page"
    headers = {
        'accept': "*/*",
        'content-type': "application/x-www-form-urlencoded",
        'user-agent': "Mozilla/5.0"
    }
    data = {
        'lsd': "AVrZo3HBsNc",
        'AccountType': "Personal",
        'name': context.user_data["name"],
        'Field1489970557888767': context.user_data["username"],
        'email': context.user_data["email"],
        'Field236858559849125': "Saudi Arabia",
        'support_form_id': "1652567838289083",
        '__user': '0',
        '__a': '1'
    }

    try:
        response = requests.post(url, headers=headers, data=data)
        if response.status_code == 200:
            await update.message.reply_text("✅ تم إرسال طلب فك باند بنجاح، سيتم الرد عليك على البريد الإلكتروني.")
        else:
            await update.message.reply_text("❌ حدث خطأ أثناء الإرسال. حاول لاحقًا.")
    except Exception as e:
        await update.message.reply_text(f"⚠️ خطأ: {e}")

def run_bot():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start_handler))
    app.add_handler(CallbackQueryHandler(start_button_handler, pattern="^start$"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_user_input))
    app.run_polling()
# By SaN @ii00hh
run_bot()
