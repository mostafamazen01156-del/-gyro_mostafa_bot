# AIClient2API integration (optional)

MOSTAFA AI can use any OpenAI-compatible endpoint. The default remains OpenRouter; the AIClient2API connection is opt-in and does not replace the Telegram bot or its handlers.

## 1. Deploy AIClient2API as a separate Railway service

Use the upstream project/image, not a copy inside this Python bot repository:

- Source: https://github.com/justlovemaki/AIClient2API
- Container image: `justlikemaki/aiclient-2-api:latest`
- Upstream runtime: Node.js 20+ (the official image already includes its runtime and startup command).
- Main web/API port: `3000`.

In Railway, create a **new service** from the Docker image `justlikemaki/aiclient-2-api:latest`. Do not change the existing MOSTAFA AI service.

Set the service variables:
- `HOST=0.0.0.0`
- `SERVER_PORT=3000`
- `REQUIRED_API_KEY=<generate a long random secret>`
- `UI_ENABLED=true`
- `LOG_LEVEL=info`

Generate a public domain for port 3000. Add persistent Railway storage mounted at:
- `/app/configs` (provider credentials and configuration)
- `/app/.private` (required to preserve the local plugin-signing key across redeploys).

Do not leave the example API key `123456` in use. Do not expose the admin console or API without authentication. On first startup, inspect the service logs for the generated administrator password; the current upstream version generates it rather than relying on the old README's `admin123` example. Change it after logging in.

Then open the console, configure at least one provider/account that you are authorized to use, and check the model list. The proxy does not itself provide model compute, API credits, or free usage.

### OAuth networking caveat

The upstream Docker image documents additional callback ports for some OAuth flows (including 8086, 1455, 56121 and 19876–19880). Railway's normal single HTTP domain on port 3000 does not automatically make all those callback ports reachable. Before choosing an OAuth provider, verify that its callback can be exposed/routed on Railway; otherwise use a provider/authentication method supported by the available network path. Do not assume every upstream provider flow will work on a one-port deployment.

## 2. Point MOSTAFA AI at the proxy

In the existing MOSTAFA AI Railway service, set:

- `AI_BASE_URL=https://<your-aiclient2api-domain>/v1`
- `AI_API_KEY=<the same secret as AIClient2API REQUIRED_API_KEY>`
- `AI_MODEL=<an exact model id returned by GET /v1/models>`
- `AI_CODE_MODEL=<an exact model id returned by GET /v1/models>`

Use the exact model IDs returned by the deployed proxy; do not guess them. Keep the existing `OPENROUTER_API_KEY` variable if you want to switch back quickly. If `AI_BASE_URL` is omitted, the bot continues using OpenRouter at `https://openrouter.ai/api/v1`; if `AI_API_KEY` is omitted, it falls back to `OPENROUTER_API_KEY`.

After both services are configured, redeploy MOSTAFA AI and test a short request, a coding request, and a longer request. If the proxy fails, restore the default by removing `AI_BASE_URL` and `AI_API_KEY` (or set the base URL back to OpenRouter and use the OpenRouter key).

## 3. Safety and licensing

- Keep both API keys private; never paste them into Telegram or commit them to Git.
- Keep AIClient2API separate from the Telegram bot so either service can be restarted independently.
- The upstream project is GPL-3.0. If you modify or redistribute its source or a derivative, comply with the license and preserve required notices.
- This guide does not create the Railway service or configure your Railway account. Those steps require an action in your Railway dashboard.
