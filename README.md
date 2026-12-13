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
AI_MODEL=openrouter/free
AI_CODE_MODEL=openrouter/free
AI_REASONING_EFFORT=high
DATABASE_PATH=mostafa_ai.db
MAX_HISTORY_MESSAGES=20
MAX_OUTPUT_TOKENS=8000
```

Separate multiple administrator IDs with commas. Never publish real API keys or bot tokens.

### Specialist model routing

The AI engine automatically selects a task profile for coding, security, research,
reasoning, Arabic-language, and general requests. Existing `AI_MODEL` and
`AI_CODE_MODEL` remain the defaults, so current deployments keep working unchanged.

Optional specialist model variables can override the general model for selected tasks:
`AI_SECURITY_MODEL`, `AI_RESEARCH_MODEL`, `AI_REASONING_MODEL`, and
`AI_ARABIC_MODEL`. Leave them unset to use the existing general model. These are
model identifiers, not API keys.

This routing selects a model only; it does not itself provide live web search,
independent multi-agent execution, image/audio/document processing, or sandboxed
code execution. Those capabilities require separate implementations and tests.

### Model selection

The default configuration uses OpenRouter's free-model router for both general and coding requests. This is a best-effort free routing option, not a guarantee of uninterrupted availability or identical model quality. Hosting environment variables override these defaults. Remove any old paid AI_MODEL or AI_CODE_MODEL overrides from your hosting settings if you want the repository defaults to take effect.

OpenRouter may report usage and cost per request. Check the OpenRouter dashboard for the authoritative billing total. A free router can still have availability limits, and a Telegram bot's API usage is separate from a ChatGPT subscription.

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
- `/code`, `/debug`, `/explain`, `/optimize`, `/review`, `/build`, `/research` - Send focused requests to specialist routing.
- `/run LANGUAGE CODE` - Execute user-provided code in an E2B cloud sandbox (requires E2B_API_KEY).
- Send an image, document, or voice message to analyze/transcribe it (voice requires OPENAI_API_KEY).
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
- Vision requires a vision-capable OpenRouter model. Voice transcription requires a separate OpenAI API key. Live web research requires a Tavily API key. These integrations remain unavailable until their respective credentials are configured.
- Test the bot and monitor API usage before production use.

## Security

- Keep all API keys private.
- Do not commit `.env` files.
- Use hosting secrets.
- Use defensive and authorized cybersecurity practices.

## Project

MOSTAFA AI

Version: 1.5.0


## Operational statistics

The owner-only `/stats` dashboard reports registered users, banned users, saved messages, AI request success/failure counts, success rate, average latency, model usage, token counts, and provider-reported costs. Request telemetry stores operational metadata only; it does not store prompts or generated answers. Cost fields may remain zero when the upstream provider does not return cost metadata, so OpenRouter's dashboard remains authoritative.

The AI prompt explicitly supports benign cybersecurity learning and authorized lab practice. It still does not provide credential theft or unauthorized access instructions. No prompt can guarantee that every third-party model response will be perfect; model behavior and availability vary by provider.


## Advanced runtime and safety boundaries

- Multi-agent planning and review are limited to complex coding, security, and reasoning tasks to avoid unnecessary calls on simple chat.
- Web retrieval is opt-in and uses Tavily; without TAVILY_API_KEY the assistant does not claim to have searched the live web.
- Document extraction is size- and format-bounded. Extracted file contents are treated as untrusted data.
- Code execution is delegated to E2B cloud sandboxes, never the Telegram bot process. It is unavailable until E2B_API_KEY is configured.
- Audio transcription uses the OpenAI transcription API only when OPENAI_API_KEY is configured.
- The bot does not gain new service credentials automatically. Configure optional keys in Railway Variables only if you choose to enable those services.
