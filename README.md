# MOSTAFA AI 🤖

An Arabic and English AI assistant powered by Telegram and OpenRouter.

## Features

- Arabic and English conversations.
- AI-powered question answering.
- Programming help and code explanations.
- Ethical and defensive cybersecurity guidance.
- Per-user conversation history stored in SQLite.
- Owner-only statistics, ban, and unban commands.
- Persistent user bans stored in SQLite.
- Telegram bot interface.
- TikTok video downloads through yt-dlp for publicly accessible videos.

## Project Structure

```text
bot.py
config.py
database.py
ai_engine.py
admin.py
tiktok_downloader.py
requirements.txt
.gitignore
README.md
```

## Requirements

- Python 3.10 or newer.
- Telegram Bot Token.
- OpenRouter API Key.
- A hosting service that supports Python and persistent storage.

## Environment Variables

Configure these variables in your hosting service:

```env
BOT_TOKEN=your_telegram_bot_token
OPENROUTER_API_KEY=your_openrouter_api_key
ADMIN_IDS=your_telegram_user_id
AI_MODEL=openrouter/free
DATABASE_PATH=mostafa_ai.db
```

Separate multiple administrator IDs with commas. Never publish real API keys or bot tokens.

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
- `/menu` - Open the interactive command center.
- `/status` - Show basic application status.
- `/code`, `/debug`, `/explain`, `/optimize`, `/review`, `/build` - Send a focused request to the AI assistant.
- `/reset` - Clear your conversation history.
- `/tiktok LINK` - Download a public TikTok video; sending a supported TikTok link directly also starts a download.
- `/admin` - Show the owner command list.
- `/stats` - Show bot statistics (owner only).
- `/ban USER_ID` - Permanently ban a user (owner only).
- `/unban USER_ID` - Remove a user's ban (owner only).

## Important Notes

- The bot requires an active hosting service to run continuously.
- SQLite data must be stored on persistent storage or it may be lost when the host restarts or redeploys.
- Set `ADMIN_IDS` to your numeric Telegram user ID, or owner commands will not be available.
- AI model availability, limits, and pricing depend on OpenRouter and the selected model.
- TikTok downloads require a publicly accessible video and may fail if TikTok blocks access or the file exceeds the bot's 49 MB upload limit.
- Test the bot before production use.

## Security

- Keep all API keys private.
- Do not commit `.env` files.
- Use secure hosting secrets.
- Use ethical and authorized cybersecurity practices.

## Project

MOSTAFA AI

Version: 1.2.0
