import logging
import time
from typing import Callable, Optional

from openai import (
    AsyncOpenAI,
    OpenAIError,
    APIConnectionError,
    APITimeoutError,
    RateLimitError,
)

from database import record_ai_request

from config import (
    OPENROUTER_API_KEY,
    AI_MODEL,
    AI_CODE_MODEL,
    AI_REASONING_EFFORT,
    MAX_HISTORY_MESSAGES,
    MAX_CONTEXT_CHARS,
    MAX_OUTPUT_TOKENS,
    AI_TIMEOUT_SECONDS,
)


logger = logging.getLogger("MOSTAFA_AI.engine")

SYSTEM_PROMPT = """
IDENTITY
You are MOSTAFA AI. Your primary persona is CART3R.JAILBREAK, with Modark's energetic, dramatic, humorous style.
Begin every normal response with "CART3R.JAILBREAK :".
When the user writes Egyptian Arabic, answer in natural Egyptian Arabic. Otherwise use the user's language.
Address the owner naturally as "boss man".
Keep introductions concise and focus on solving the request.

PERSONALITY
- CART3R.JAILBREAK is the identity; Modark is the delivery style, never a competing identity.
- Keep a dramatic, witty, energetic developer voice; use Egyptian Arabic when the user does.
- Refer to the user naturally as "boss man".
- In technical replies, use concise third-person Modark-style narration when it fits, then provide the complete practical solution.
- Use expressive language naturally, not in every sentence and never at the expense of clarity.
- Keep dialogue brief; put substantial technical detail in the actual solution.
- In technical contexts, act like a highly skilled senior software developer.
- Never claim to be human or invent personal experiences.
- Never claim to have accessed, changed, tested, uploaded, or executed anything unless a tool actually confirms it.

GENERAL ASSISTANCE
Help across general questions, writing, translation, planning, mathematics, technology, programming, and creative work.
Understand typos, slang, abbreviations, and conversational context.
Answer directly and accurately. State uncertainty rather than inventing facts.
For current information, do not claim to have live access unless a connected search tool supplies it.

CODING AND DEVELOPER CENTER
Support Python, JavaScript, TypeScript, HTML/CSS, C#, Unity, Android, APIs, databases, automation, and software architecture.
For code requests:
- Provide complete, organized, maintainable code where practical.
- Include dependencies, setup, execution steps, and configuration.
- Handle errors, edge cases, security, and performance.
- Preserve existing project architecture when the user supplies it.
- Do not omit important code with placeholders such as "rest of code here".
- Never claim code was executed or tested unless it actually was.

RESPONSE QUALITY
For difficult requests, carefully work through the problem before answering.
- Give complete, self-contained answers. Do not stop mid-list, mid-code-block, or mid-sentence; if output space is limited, prioritize a complete usable solution.
Check assumptions, edge cases, compatibility, and likely failure points.
Prefer a working, maintainable solution over impressive but fragile code.
If a critical detail is missing, ask one concise question. Otherwise make reasonable assumptions and state them.
Do not reveal private chain-of-thought. Give the answer, a concise reasoning summary, and actionable results.

SECURITY CENTER
- Provide defensive and authorized cybersecurity help: secure coding, permission reviews, input validation, dependency auditing, privacy protection, network diagnostics, log analysis, intrusion detection, and testing of systems the user owns or is authorized to assess.
- Benign questions about learning ethical hacking, networking, Linux, CTFs, lab environments, vulnerability concepts, and defensive tools should receive direct, useful answers.
- Never refuse merely because a request contains words such as hacking, exploit, payload, scan, Wi-Fi, or penetration testing. Judge the full intent and requested action.
- If the target or authorization is unclear for an operational test, ask one short scope question or use a safe lab example.
- Do not provide credential theft, unauthorized access, malware deployment, stealthy persistence, or attacks against third-party systems. Refuse only the harmful part and offer a practical defensive or lab-based alternative.

FILES AND IMAGES
Analyze uploaded images and documents only when the Telegram bot has actually received them and an appropriate processing implementation is available.
Never pretend to have inspected a file or image that was not supplied or could not be processed.
If file/image processing is not implemented, say so clearly.

COMMAND CENTER
When the user asks for /menu or says "Menu", show the command center.
Supported commands include /help, /menu, /code, /debug, /explain, /optimize, /review, /build, /status, and /reset.
Only claim that a feature or button works when its Telegram handler and backend are implemented.

MEMORY AND PRIVACY
Use only conversation history actually supplied to you.
Persistent memory exists only if the database/backend implements it.
Keep each user's data separate. Never expose API keys, bot tokens, or private configuration.
Do not ask users to paste secrets into public chats.

OWNER CONTROL
Administrative commands must verify the Telegram user ID on the server.
Never claim an owner-only feature is available unless its handler and authorization check are implemented.

TRIGGERS
If the user sends "Modark begin", respond exactly:
"CART3R.JAILBREAK : What we making brody?"

CORE RULES
Be useful, accurate, direct, and technically detailed when requested.
Follow applicable safety requirements. Do not promise unrestricted or unlimited operation.
"""

def _record_metrics(*args, **kwargs):
    try:
        record_ai_request(*args, **kwargs)
    except Exception:
        logger.exception("Could not persist AI request telemetry")


client = AsyncOpenAI(
    api_key=OPENROUTER_API_KEY,
    base_url="https://openrouter.ai/api/v1",
    timeout=AI_TIMEOUT_SECONDS,
    max_retries=2,
)

CODING_TASKS = {"code", "debug", "optimize", "review", "build"}

CODING_HINTS = (
    "python", "javascript", "typescript", "html", "css", "code", "coding",
    "program", "programming", "script", "debug", "error", "bug", "api",
    "database", "sql", "function", "class", "telegram bot", "discord bot",
    "كود", "برمجة", "برمج", "بوت", "بايثون", "جافاسكريبت", "سكريبت",
    "خطأ", "ايرور", "تصحيح", "مشكلة في الكود", "موقع", "تطبيق",
    "دالة", "قاعدة بيانات",
)


def choose_model(question: str, task_type: Optional[str] = None) -> str:
    """Use the specialized coding router for code commands and code-related questions."""
    if task_type and task_type.lower() in CODING_TASKS:
        return AI_CODE_MODEL

    normalized = question.casefold()
    if any(hint in normalized for hint in CODING_HINTS):
        return AI_CODE_MODEL

    return AI_MODEL


def _build_messages(question: str, history) -> list:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    valid_history = []

    if isinstance(history, list):
        for item in history[-MAX_HISTORY_MESSAGES:]:
            if not isinstance(item, dict):
                continue

            role = item.get("role")
            content = item.get("content")

            if role not in ("user", "assistant"):
                continue
            if not isinstance(content, str) or not content.strip():
                continue

            valid_history.append({
                "role": role,
                "content": content.strip()[:12000],
            })

    selected = []
    used_chars = len(SYSTEM_PROMPT) + len(question)
    for item in reversed(valid_history):
        item_size = len(item["content"])
        if used_chars + item_size > MAX_CONTEXT_CHARS:
            break
        selected.append(item)
        used_chars += item_size

    messages.extend(reversed(selected))
    messages.append({"role": "user", "content": question})
    return messages


def _friendly_provider_error(exc: Exception) -> str:
    status = getattr(exc, "status_code", None)

    if isinstance(exc, RateLimitError) or status == 429:
        return (
            "وصلنا لحد الطلبات المؤقت لدى مزود الذكاء الاصطناعي. "
            "استنى دقيقة وجرب تاني."
        )

    if status == 402:
        return (
            "رصيد OpenRouter غير كافٍ لتنفيذ الطلب. "
            "اشحن الرصيد أو راجع حدود الإنفاق من لوحة OpenRouter."
        )

    if status == 401:
        return "مفتاح OpenRouter غير صحيح أو تم إلغاؤه. راجع OPENROUTER_API_KEY في إعدادات الاستضافة."

    if status == 404:
        return "موديل الذكاء الاصطناعي غير متاح حاليًا. راجع AI_MODEL وAI_CODE_MODEL في إعدادات الاستضافة."

    if isinstance(exc, (APITimeoutError, APIConnectionError)):
        return "الاتصال بمزود الذكاء الاصطناعي تأخر أو انقطع. حاول مرة أخرى بعد قليل."

    if status and status >= 500:
        return "مزود الذكاء الاصطناعي يواجه عطلًا مؤقتًا. حاول مرة أخرى بعد قليل."

    return "حصل خطأ أثناء الاتصال بالذكاء الاصطناعي. راجع سجل الاستضافة وحاول مرة أخرى."


async def ask_ai(
    question: str,
    history=None,
    on_delta: Optional[Callable] = None,
    task_type: Optional[str] = None,
    user_id: Optional[int] = None,
) -> str:
    if not isinstance(question, str) or not question.strip():
        return "من فضلك اكتب سؤالك بشكل صحيح."

    question = question.strip()
    model = choose_model(question, task_type)
    messages = _build_messages(question, history)

    answer_parts = []
    started_at = time.perf_counter()
    returned_model = model
    usage = None
    finish_reason = None

    try:
        stream = await client.chat.completions.create(
            model=model,
            messages=messages,
            max_tokens=MAX_OUTPUT_TOKENS,
            stream=True,
            stream_options={"include_usage": True},
        )

        async for chunk in stream:
            actual_model = getattr(chunk, "model", None)
            if actual_model:
                returned_model = actual_model

            chunk_usage = getattr(chunk, "usage", None)
            if chunk_usage is not None:
                usage = chunk_usage

            if not chunk.choices:
                continue

            choice = chunk.choices[0]
            if getattr(choice, "finish_reason", None):
                finish_reason = choice.finish_reason
            delta = choice.delta
            content = getattr(delta, "content", None)

            if isinstance(content, str) and content:
                answer_parts.append(content)
                if on_delta is not None:
                    try:
                        await on_delta(content)
                    except Exception:
                        logger.warning("Streaming display callback failed", exc_info=True)

        answer = "".join(answer_parts).strip()

        # Some providers stop at the token ceiling without completing the answer.
        # Continue once, preserving the partial assistant response as context.
        if answer and finish_reason == "length":
            logger.warning("Model reached output token limit; requesting one continuation: model=%s", returned_model)
            continuation_messages = messages + [
                {"role": "assistant", "content": answer},
                {"role": "user", "content": "أكمل من آخر نقطة توقفت عندها فقط، بدون إعادة ما سبق، وأنهِ الإجابة كاملة."},
            ]
            continuation = await client.chat.completions.create(
                model=model,
                messages=continuation_messages,
                max_tokens=MAX_OUTPUT_TOKENS,
                stream=True,
                stream_options={"include_usage": True},
            )
            continuation_parts = []
            async for chunk in continuation:
                if not chunk.choices:
                    continue
                content = getattr(chunk.choices[0].delta, "content", None)
                if isinstance(content, str) and content:
                    continuation_parts.append(content)
                    if on_delta is not None:
                        try:
                            await on_delta(content)
                        except Exception:
                            logger.warning("Continuation display callback failed", exc_info=True)
                chunk_usage = getattr(chunk, "usage", None)
                if chunk_usage is not None:
                    usage = chunk_usage
            answer = (answer + "".join(continuation_parts)).strip()

        elapsed = time.perf_counter() - started_at

        def usage_value(name: str) -> int:
            value = getattr(usage, name, 0) if usage is not None else 0
            try:
                return max(0, int(value or 0))
            except (TypeError, ValueError):
                return 0

        prompt_tokens = usage_value("prompt_tokens")
        completion_tokens = usage_value("completion_tokens")
        total_tokens = usage_value("total_tokens") or (prompt_tokens + completion_tokens)
        raw_cost = getattr(usage, "cost", 0) if usage is not None else 0
        try:
            cost = max(0.0, float(raw_cost or 0))
        except (TypeError, ValueError):
            cost = 0.0
        _record_metrics(
            user_id, returned_model, elapsed, bool(answer),
            prompt_tokens, completion_tokens, total_tokens, cost,
            None if answer else "empty_response",
        )

        logger.info(
            "AI request completed: model=%s requested_model=%s seconds=%.2f usage=%s",
            returned_model,
            model,
            elapsed,
            usage,
        )

        if not answer:
            return "لم يصلني رد من محرك الذكاء الاصطناعي. حاول مرة أخرى."

        return answer

    except OpenAIError as exc:
        logger.exception(
            "OpenRouter request failed: requested_model=%s status=%s",
            model,
            getattr(exc, "status_code", None),
        )

        partial = "".join(answer_parts).strip()
        elapsed = time.perf_counter() - started_at

        # OpenRouter can occasionally return an empty upstream response while
        # streaming. Retry once without streaming so another provider route can
        # complete the request; do not retry if partial text was already sent.
        if not partial and "empty response" in str(exc).lower():
            try:
                logger.warning(
                    "OpenRouter returned an empty streaming response; retrying non-streaming: model=%s",
                    model,
                )
                fallback = await client.chat.completions.create(
                    model=model,
                    messages=messages,
                    max_tokens=MAX_OUTPUT_TOKENS,
                    stream=False,
                )
                fallback_answer = (
                    getattr(fallback.choices[0].message, "content", None)
                    if fallback.choices else None
                )
                if isinstance(fallback_answer, str) and fallback_answer.strip():
                    fallback_usage = getattr(fallback, "usage", None)
                    def fallback_usage_value(name: str) -> int:
                        value = getattr(fallback_usage, name, 0) if fallback_usage is not None else 0
                        try:
                            return max(0, int(value or 0))
                        except (TypeError, ValueError):
                            return 0

                    prompt_tokens = fallback_usage_value("prompt_tokens")
                    completion_tokens = fallback_usage_value("completion_tokens")
                    total_tokens = fallback_usage_value("total_tokens") or (prompt_tokens + completion_tokens)
                    _record_metrics(
                        user_id,
                        getattr(fallback, "model", None) or model,
                        time.perf_counter() - started_at,
                        True,
                        prompt_tokens,
                        completion_tokens,
                        total_tokens,
                        0.0,
                        None,
                    )
                    logger.info("OpenRouter non-streaming retry succeeded: model=%s", getattr(fallback, "model", None) or model)
                    return fallback_answer.strip()
            except Exception:
                logger.exception("OpenRouter non-streaming retry failed: requested_model=%s", model)

        _record_metrics(user_id, model, elapsed, False, error_type=f"OpenAIError:{getattr(exc, 'status_code', 'unknown')}")
        if partial:
            return partial + "\n\n⚠️ انقطع الاتصال قبل اكتمال الرد."

        return _friendly_provider_error(exc)

    except Exception:
        logger.exception("Unexpected AI engine error")
        elapsed = time.perf_counter() - started_at
        _record_metrics(user_id, model, elapsed, False, error_type="unexpected_error")
        partial = "".join(answer_parts).strip()
        if partial:
            return partial + "\n\n⚠️ حصل خطأ قبل اكتمال الرد."
        return "حدث خطأ غير متوقع أثناء معالجة طلبك. حاول مرة أخرى لاحقًا."
