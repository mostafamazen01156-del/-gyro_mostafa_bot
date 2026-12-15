import asyncio
import json
import logging
import os
import re
import time
from typing import Callable, Optional

import requests
from database import record_ai_request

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

GEMINI_URL = (
    "https://gemini.google.com/_/BardChatUi/data/"
    "assistant.lamda.BardFrontendService/StreamGenerate"
)
GEMINI_COOKIES = os.getenv("GEMINI_COOKIES", "").strip()
GEMINI_AT = os.getenv("GEMINI_AT", "").strip()
GEMINI_AT_PREFIX = os.getenv("GEMINI_AT_PREFIX", "AD1_LW54Xy6Jn-ag58IsMOoVwM0q").strip()
REQUEST_TIMEOUT = float(os.getenv("AI_TIMEOUT_SECONDS", "90"))


def _record_metrics(*args, **kwargs):
    try:
        record_ai_request(*args, **kwargs)
    except Exception:
        logger.exception("Could not persist AI request telemetry")


def _extract_answer(raw: str) -> str:
    # Gemini's private web endpoint does not have a stable public response schema.
    # Try to decode nested JSON strings and collect plausible text fragments.
    fragments = []
    for line in raw.splitlines():
        candidate = line.strip()
        if not candidate or candidate.startswith(")]}'"):
            continue
        try:
            parsed = json.loads(candidate)
            stack = [parsed]
            while stack:
                item = stack.pop()
                if isinstance(item, str):
                    if len(item.strip()) > 20 and not item.startswith(("http", "wrb.fr")):
                        fragments.append(item)
                elif isinstance(item, list):
                    stack.extend(item)
                elif isinstance(item, dict):
                    stack.extend(item.values())
        except Exception:
            continue

    if fragments:
        # Prefer the longest natural-language fragment, avoiding raw protocol blobs.
        return max(fragments, key=len).strip()

    matches = re.findall(r'"((?:\\.|[^"\\]){40,})"', raw)
    if matches:
        decoded = []
        for value in matches:
            try:
                decoded.append(json.loads('"' + value + '"'))
            except Exception:
                pass
        if decoded:
            return max(decoded, key=len).strip()
    return ""


def _request_gemini(prompt: str) -> str:
    # Based on the request format supplied by the project owner.
    headers = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Mobile Safari/537.36",
        "sec-ch-ua": '"Chromium";v="137", "Not/A)Brand";v="24"',
        "x-goog-ext-525005358-jspb": '["89A40A2D-E5BD-4DDF-B331-3CB799D8BC34",1]',
        "x-same-domain": "1",
        "sec-ch-ua-arch": '""',
        "sec-ch-ua-platform-version": '"14.0.0"',
        "sec-ch-ua-full-version-list": '"Chromium";v="137.0.7337.0", "Not/A)Brand";v="24.0.0.0"',
        "sec-ch-ua-bitness": '""',
        "sec-ch-ua-model": '"Infinix X6833B"',
        "sec-ch-ua-wow64": "?0",
        "sec-ch-ua-platform": '"Android"',
        "x-goog-ext-525001261-jspb": '[1,null,null,null,"fbb127bbb056c959",null,null,0,[4,5,6,8],null,null,1,null,null,1,1,"D4E00E0A-84A2-482B-ABF8-EF44842DEA08"]',
        "x-goog-ext-73010989-jspb": "[0]",
        "sec-ch-ua-mobile": "?1",
        "sec-ch-ua-full-version": '"137.0.7337.0"',
        "x-goog-ext-73010990-jspb": "[0,0,0]",
        "origin": "https://gemini.google.com",
        "x-client-data": "CPHhygE=",
        "sec-fetch-site": "same-origin",
        "sec-fetch-mode": "cors",
        "sec-fetch-dest": "empty",
        "referer": "https://gemini.google.com/",
        "accept-language": "ar-IQ,ar;q=0.9,en-US;q=0.8,en;q=0.7",
        "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8",
    }
    if GEMINI_COOKIES:
        headers["Cookie"] = GEMINI_COOKIES

    # The at value is session-bound and may expire; configure GEMINI_AT in hosting
    # when a current value is available. The timestamp fallback is not guaranteed.
    at_value = GEMINI_AT or f"{GEMINI_AT_PREFIX}:{time.time()}"
    nested_request = json.dumps([[prompt, 0]], ensure_ascii=False, separators=(",", ":"))
    request_data = {
        "f.req": json.dumps([None, nested_request], ensure_ascii=False, separators=(",", ":")),
        "at": at_value,
    }

    response = requests.post(
        GEMINI_URL,
        params={},
        data=request_data,
        headers=headers,
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()

    # Preserve the supplied extraction pattern, but handle an empty match safely.
    all_texts = re.findall(r'"([^"]{30,}[\u0621-\u064A]+[^"]*)"', response.text)
    if all_texts:
        return max(all_texts, key=len).strip()

    answer = _extract_answer(response.text)
    if not answer:
        raise RuntimeError(
            "Gemini Web لم يرجع نصًا قابلًا للاستخراج. قد تكون قيمة at انتهت "
            "أو أن Cookies/جلسة Google مطلوبة أو أن صيغة endpoint تغيّرت."
        )
    return answer

async def ask_ai(
    question: str,
    history=None,
    on_delta: Optional[Callable] = None,
    task_type: Optional[str] = None,
    user_id: Optional[int] = None,
) -> str:
    if not isinstance(question, str) or not question.strip():
        return "من فضلك اكتب سؤالك بشكل صحيح."

    parts = [SYSTEM_PROMPT]
    if isinstance(history, list):
        for item in history[-20:]:
            if not isinstance(item, dict):
                continue
            role = item.get("role", "user")
            content = item.get("content", "")
            if role in ("user", "assistant") and isinstance(content, str) and content.strip():
                parts.append(f"{role}: {content.strip()[:6000]}")
    parts.append(f"user: {question.strip()}")
    prompt = "\n\n".join(parts)

    started = time.perf_counter()
    try:
        answer = await asyncio.to_thread(_request_gemini, prompt)
        if on_delta is not None:
            try:
                result = on_delta(answer)
                if hasattr(result, "__await__"):
                    await result
            except Exception:
                logger.warning("Streaming display callback failed", exc_info=True)

        _record_metrics(
            user_id, "gemini-web-experimental",
            time.perf_counter() - started, True,
            0, 0, 0, 0.0, None,
        )
        return answer

    except requests.RequestException as exc:
        logger.exception("Gemini Web request failed")
        _record_metrics(
            user_id, "gemini-web-experimental",
            time.perf_counter() - started, False,
            error_type=type(exc).__name__,
        )
        return "تعذر الاتصال بـ Gemini Web. قد تكون الجلسة غير متاحة أو endpoint تغيّر."

    except Exception as exc:
        logger.exception("Gemini Web engine failed")
        _record_metrics(
            user_id, "gemini-web-experimental",
            time.perf_counter() - started, False,
            error_type=type(exc).__name__,
        )
        return f"فشل اختبار Gemini Web: {str(exc)[:350]}"
