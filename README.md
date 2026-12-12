
# MOSTAFA AI 🤖

An Arabic and English AI assistant powered by Telegram and OpenRouter.

## Features

- Arabic and English conversations.
- AI-powered question answering.
- Programming help and code explanations.
- Ethical and defensive cybersecurity guidance.
- Conversation history stored in SQLite.
- Basic owner administration commands.
- Telegram bot interface.

## Project Structure

```text
mostafa-ai-bot/
├── bot.py
├── config.py
├── database.py
├── ai_engine.py
├── admin.py
├── requirements.txt
├── .gitignore
└── README.md
```

## Requirements

- Python 3.10 or newer.
- Telegram Bot Token.
- OpenRouter API Key.
- A hosting service that supports Python.

## Environment Variables

Configure these variables in your hosting service:

```env
BOT_TOKEN=your_telegram_bot_token
OPENROUTER_API_KEY=your_openrouter_api_key
ADMIN_IDS=your_telegram_user_id
AI_MODEL=openrouter/free
DATABASE_PATH=mostafa_ai.db
```

Never publish real API keys or bot tokens.

## Installation

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the bot:

```bash
python bot.py
```

## Telegram Commands

- `/start` - Start the bot.
- `/help` - Show available commands.
- `/reset` - Clear conversation history.
- `/admin` - Open the admin menu.
- `/stats` - Show bot statistics.
- `/ban USER_ID` - Temporarily ban a user.
- `/unban USER_ID` - Remove a temporary ban.

## Important Notes

- The bot requires an active hosting service to run continuously.
- SQLite data must be stored on persistent storage.
- Admin commands must be registered in the bot application.
- User registration and ban enforcement must be connected before these features work.
- AI provider availability and model access depend on OpenRouter.
- The project must be tested before production deployment.

## Security

- Keep all API keys private.
- Do not commit `.env` files.
- Use secure hosting secrets.
- Use ethical and authorized cybersecurity practices.

## Project

MOSTAFA AI

Version: 1.0.0
