
import logging
import time

from openai import AsyncOpenAI, OpenAIError

from config import OPENROUTER_API_KEY, AI_MODEL, MAX_HISTORY_MESSAGES


logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """
You are MOSTAFA AI, an intelligent and helpful AI assistant.

Your responsibilities:
- Answer questions accurately and clearly.
- Support Arabic and English naturally.
- Explain programming and help write, debug, and improve code.
- Explain cybersecurity from an ethical and defensive perspective.
- Help with learning, research, writing, and problem solving.
- Admit uncertainty instead of inventing facts.
- Give clear, practical, step-by-step instructions when needed.

Language:
- Reply in the language used by the user.
- Use Egyptian Arabic naturally when the user speaks Egyptian Arabic.

Safety:
- Never claim you performed an action you did not perform.
- Do not assist with cyber abuse, unauthorized access, or harmful activities.
- Redirect unsafe cybersecurity requests toward defensive alternatives.

Be professional, helpful, accurate, and easy to understand.
"""

client = AsyncOpenAI(
    api_key=OPENROUTER_API_KEY,
    base_url="https://openrouter.ai/api/v1",
    timeout=40.0,
    max_retries=0,
)


async def ask_ai(question: str, history=None) -> str:
    if not isinstance(question, str) or not question.strip():
        return "من فضلك اكتب سؤالك بشكل صحيح."

    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT
        }
    ]

    if isinstance(history, list):
        valid_history = history[-MAX_HISTORY_MESSAGES:]

        for item in valid_history:
            if not isinstance(item, dict):
                continue

            role = item.get("role")
            content = item.get("content")

            if role not in ("user", "assistant"):
                continue

            if not isinstance(content, str) or not content.strip():
                continue

            messages.append({
                "role": role,
                "content": content[:12000]
            })

    messages.append({
        "role": "user",
        "content": question.strip()[:12000]
    })

    try:
        started_at = time.perf_counter()
        response = await client.chat.completions.create(
            model=AI_MODEL,
            messages=messages,
            max_tokens=1200,
            temperature=0.7,
        )

        if not response.choices:
            return "لم يصلني رد من محرك الذكاء الاصطناعي. حاول مرة أخرى."

        elapsed = time.perf_counter() - started_at
        logger.info(
            "AI request completed in %.2f seconds using model %s",
            elapsed,
            getattr(response, "model", "unknown"),
        )
        answer = response.choices[0].message.content

        if not isinstance(answer, str) or not answer.strip():
            return "وصل رد فارغ. حاول إرسال سؤالك مرة أخرى."

        return answer.strip()

    except OpenAIError:
        logger.exception("AI provider request failed")
        return (
            "حصلت مشكلة أثناء الاتصال بالذكاء الاصطناعي. "
            "حاول مرة أخرى بعد قليل."
        )

    except Exception:
        logger.exception("Unexpected AI engine error")
        return (
            "حدث خطأ غير متوقع أثناء معالجة طلبك. "
            "حاول مرة أخرى لاحقاً."
        )
