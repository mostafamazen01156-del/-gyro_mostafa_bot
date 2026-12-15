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

Version: 1.5.0


## Operational statistics

The owner-only `/stats` dashboard reports registered users, banned users, saved messages, AI request success/failure counts, success rate, average latency, model usage, token counts, and provider-reported costs. Request telemetry stores operational metadata only; it does not store prompts or generated answers. Cost fields may remain zero when the upstream provider does not return cost metadata, so OpenRouter's dashboard remains authoritative.

The AI prompt explicitly supports benign cybersecurity learning and authorized lab practice. It still does not provide credential theft or unauthorized access instructions. No prompt can guarantee that every third-party model response will be perfect; model behavior and availability vary by provider.


## Added practical tools

- `/search QUERY` — public web search and source-linked summaries (best-effort DuckDuckGo availability).
- `/health` — read-only process, CPU, RAM and disk snapshot when psutil is available.
- `/pycheck CODE` — parse and compile-check Python syntax without executing submitted code.
- Upload PDF, DOCX, XLSX, CSV, text, source-code or ZIP files to extract and summarize their contents. Upload limit: 20 MB.
- Explicit task dispatch routes recognized research, health and Python-check requests while ordinary chat stays on the existing AI path.


## Safe Terminal Utility Suite

The bot registers a safe terminal-style command set through `smm_views.register`:

- `/terminal` — command directory.
- `/dns DOMAIN`, `/ssl DOMAIN`, `/http URL`, `/ipinfo IP` — read-only network diagnostics. HTTP inspection rejects non-public destinations and does not follow redirects.
- `/qr TEXT`, `/json JSON` — QR generation and JSON validation/formatting.
- `/workspace`, `/workspace mkdir NAME`, `/workspace read NAME`, `/workspace write NAME | TEXT` — file operations confined to `MOSTAFA_WORKSPACE` (default `./mostafa_workspace`).
- `/sql SELECT...` — read-only SELECT/WITH queries against a separate SQLite lab database at `MOSTAFA_SQLITE_LAB`.
- `/archive` — inspect a ZIP upload without extracting it.
- `/sandbox` — reports whether an isolated runner is configured. Arbitrary shell/code execution is intentionally not run inside the bot process.

Set persistent Railway storage for the workspace and SQLite lab if files must survive redeploys. A real Python/JavaScript sandbox still requires a separately deployed, isolated container runner; setting `SANDBOX_API_URL` alone does not enable execution.


## Isolated code execution

- `/run python CODE`, `/run javascript CODE`, and `/run bash CODE` send source to a separately deployed Piston-compatible runner.
- Upload a UTF-8 `.py`, `.js`, `.mjs`, `.sh`, or `.bash` file with caption `/runfile` to execute it remotely.
- `/runtimes` lists runtimes actually advertised by the configured runner.
- The Telegram bot process never evaluates submitted source. Each remote execution is bounded by an 8-second run limit, 128 MB requested memory limit, 32 KB source limit, and a per-user cooldown.
- Configure `CODE_RUNNER_URL` to the private HTTPS endpoint of a Piston-compatible service. Optionally set `CODE_RUNNER_TOKEN` if the service is protected by bearer authentication.
- The runner itself MUST enforce container/process isolation, disable outbound networking, apply CPU/memory/PID/filesystem limits, and run without access to bot secrets or persistent bot volumes. Do not expose an unauthenticated runner to the public internet.
- This repository change adds the integration only. Execution remains unavailable until the separate runner is deployed, secured, and configured. The bot must not claim code was run when the runner is missing.

Facebook appeal handling now creates a user-reviewed draft and links to the official help center; it no longer POSTs personal details to an undocumented endpoint or treats HTTP 200 as proof an appeal was accepted.
