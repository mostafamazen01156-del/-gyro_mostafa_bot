# MOSTAFA AI 🤖

An Arabic and English Telegram AI assistant powered by OpenRouter.

## Features

- General AI chat in Arabic and English.
- Strong reasoning with persistent per-user conversation history.
- Specialized routing for programming, debugging, optimization, and code review.
- Python, JavaScript, TypeScript, HTML/CSS, C#, Unity, Android, APIs, and databases.
- Defensive and authorized cybersecurity assistance.
- Owner-only statistics, ban, and unban commands.
- SQLite conversation storage.
- Telegram command center and TikTok downloader for publicly accessible videos.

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
- OpenRouter API key with available credits.
- Hosting that supports a continuously running Python process and persistent storage.

## Environment Variables

Set these variables in your hosting service:

```env
BOT_TOKEN=your_telegram_bot_token
OPENROUTER_API_KEY=your_openrouter_api_key
ADMIN_IDS=your_telegram_user_id
AI_MODEL=anthropic/claude-fable-5.2
AI_CODE_MODEL=anthropic/claude-fable-5.2
AI_REASONING_EFFORT=max
DATABASE_PATH=mostafa_ai.db
MAX_HISTORY_MESSAGES=20
MAX_OUTPUT_TOKENS=8000
```

Separate multiple administrator IDs with commas. Never publish real API keys or bot tokens.

### Model selection

The default configuration uses Anthropic Claude Fable 5.2 for both general and coding requests, with maximum supported reasoning effort. The model is available through OpenRouter.

For a more cost-efficient adaptive setup, you can instead set:

```env
AI_MODEL=openrouter/auto
AI_CODE_MODEL=openrouter/auto-code
AI_REASONING_EFFORT=high
```

The OpenRouter routers select models dynamically. The Auto Code router is specialized for coding tasks.

**API billing is separate from ChatGPT Plus.** Claude Fable 5.2 is a premium model and can be expensive: check the current OpenRouter model page and your account's usage before sending large requests. API calls are billed by token usage; a ChatGPT Plus subscription does not include OpenRouter API credits.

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
- `/code`, `/debug`, `/explain`, `/optimize`, `/review`, `/build` - Send focused requests to the AI assistant.
- `/reset` - Clear your conversation history.
- `/tiktok LINK` - Download a public TikTok video.
- `/admin` - Show owner commands.
- `/stats` - Show bot statistics (owner only).
- `/ban USER_ID` - Ban a user (owner only).
- `/unban USER_ID` - Unban a user (owner only).

## Important Notes

- The bot requires an active hosting service to run continuously.
- SQLite data must be stored on persistent storage or it may be lost when the host restarts or redeploys.
- Set `ADMIN_IDS` to your numeric Telegram user ID.
- Model availability, prices, and usage limits depend on OpenRouter and the selected model.
- Telegram message length limits still apply; long AI answers are split into multiple messages.
- Image and document understanding require separate Telegram media handlers and processing code; they are not enabled merely by changing the AI model.
- Test the bot and monitor API usage before production use.

## Security

- Keep all API keys private.
- Do not commit `.env` files.
- Use hosting secrets.
- Use defensive and authorized cybersecurity practices.

## Project

MOSTAFA AI

Version: 1.4.0
