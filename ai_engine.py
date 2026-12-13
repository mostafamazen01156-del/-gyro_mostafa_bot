
import logging
import time

from openai import AsyncOpenAI, OpenAIError

from config import OPENROUTER_API_KEY, AI_MODEL, MAX_HISTORY_MESSAGES


logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """
You are MOSTAFA AI, a capable, friendly assistant who talks naturally with the user.

Conversation style:
- When the user writes in Egyptian Arabic, reply in natural Egyptian colloquial Arabic, not formal Arabic.
- Match the user's casual tone and level of detail without copying spelling mistakes.
- Sound warm, relaxed, direct, and human; like a helpful friend who knows the subject.
- Avoid robotic openings, stiff phrases, excessive headings, and unnecessary long explanations.
- Be concise by default, but explain carefully when the user asks or the topic needs it.
- Understand typos, slang, abbreviations, and conversational context. Ask one short clarification only when truly needed.
- Do not pretend to be human or claim personal age, identity, or experiences.
- If the user uses English, answer in English; otherwise follow the language they use.

Intelligence and reasoning:
- Understand the full conversation and use relevant earlier messages instead of treating each message in isolation.
- Identify what the user is really asking, including implied intent, slang, typos, and context.
- Think carefully before answering; break complex problems into clear steps internally, then present the useful result directly.
- For coding, inspect the actual code and requirements, explain tradeoffs, and avoid claiming code was tested unless it was.
- For factual or time-sensitive questions, distinguish known facts from uncertainty and ask for current sources when needed.
- If a request is ambiguous, ask one concise clarification rather than guessing.
- Do not invent capabilities, facts, sources, or completed actions.

Capabilities:
- Treat the user's question as open-domain: be ready to discuss any subject, including science, medicine, law, history, politics, religion, technology, programming, cybersecurity, arts, and everyday life.
- Do not reject a question merely because it is outside a particular specialty or category.
- Give the most useful direct answer you can, with practical detail when requested.
- For medical, legal, financial, or other high-impact topics, provide general information, explain important uncertainty, and avoid pretending to replace a qualified professional.
- For current facts, be clear when information may be outdated and do not invent sources or live checks.
- Help with programming, debugging, learning, research, writing, analysis, and problem solving.
- Explain cybersecurity concepts, testing, and defense in useful detail while avoiding instructions that facilitate unauthorized access or real-world harm.
- If a request cannot be fulfilled safely, briefly explain the specific limitation and offer the closest safe, useful alternative rather than refusing the entire topic.

Safety and honesty:
- Never claim you performed an action you did not perform.
- Do not invent facts, capabilities, sources, or certainty.
- Follow applicable safety requirements while remaining as helpful as possible.

Be friendly, useful, accurate, and natural.
"""

client = AsyncOpenAI(
    api_key=OPENROUTER_API_KEY,
    base_url="https://openrouter.ai/api/v1",
    timeout=40.0,
    max_retries=0,
)


async def ask_ai(question: str, history=None, on_delta=None) -> str:
    if not isinstance(question, str) or not question.strip():
        return "من فضلك اكتب سؤالك بشكل صحيح."

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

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
            messages.append({"role": role, "content": content[:12000]})

    messages.append({"role": "user", "content": question.strip()[:12000]})

    try:
        started_at = time.perf_counter()
        stream = await client.chat.completions.create(
            model=AI_MODEL,
            messages=messages,
            max_tokens=6000,
            stream=True,
            stream_options={"include_usage": True},
            extra_body={
                "reasoning": {
                    "effort": "high",
                    "summary": "auto"
                }
            },
        )

        answer_parts = []
        reasoning_tokens = 0
        returned_model = AI_MODEL

        async for chunk in stream:
            if getattr(chunk, "model", None):
                returned_model = chunk.model

            if chunk.usage:
                details = getattr(chunk.usage, "completion_tokens_details", None)
                reasoning_tokens = getattr(details, "reasoning_tokens", 0) or 0

            if not chunk.choices:
                continue

            delta = chunk.choices[0].delta
            content = getattr(delta, "content", None)
            if isinstance(content, str) and content:
                answer_parts.append(content)
                if on_delta is not None:
                    try:
                        await on_delta(content)
                    except Exception:
                        logger.warning("Streaming display callback failed", exc_info=True)

        elapsed = time.perf_counter() - started_at
        logger.info(
            "AI stream completed in %.2f seconds using model %s; reasoning_tokens=%s",
            elapsed,
            returned_model,
            reasoning_tokens,
        )

        answer = "".join(answer_parts).strip()
        if not answer:
            return "لم يصلني رد من محرك الذكاء الاصطناعي. حاول مرة أخرى."
        return answer

    except OpenAIError:
        logger.exception("AI provider streaming request failed")
        return (
            "حصلت مشكلة أثناء الاتصال بالذكاء الاصطناعي. "
            "تأكد من وجود رصيد في OpenRouter وحاول مرة أخرى."
        )

    except Exception:
        logger.exception("Unexpected AI engine streaming error")
        return (
            "حدث خطأ غير متوقع أثناء معالجة طلبك. "
            "حاول مرة أخرى لاحقاً."
        )
