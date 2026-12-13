"""Bounded planner/reviewer orchestration for complex requests."""
from typing import Any

COMPLEX_PROFILES = {"coding", "security", "reasoning"}


def should_use_multi_agent(profile: str, question: str, enabled: bool = True) -> bool:
    if not enabled or profile not in COMPLEX_PROFILES:
        return False
    text = (question or "").casefold()
    signals = (
        "full project", "complete project", "production", "architecture",
        "multiple files", "refactor", "security audit", "review this code",
        "debug this", "step by step", "مشروع كامل", "كامل", "من الصفر",
        "راجع الكود", "حل المشكلة", "حلل الخطأ", "هيكل المشروع",
        "نظام متكامل", "معمارية", "ثغرات",
    )
    return len(text) >= 180 or any(term in text for term in signals)


async def create_plan(client: Any, question: str, model: str, timeout: float) -> str:
    response = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": (
                "You are the planning specialist in a multi-agent assistant. "
                "Create a concise, actionable checklist. Identify assumptions, "
                "edge cases, and verification steps. Do not answer the user."
            )},
            {"role": "user", "content": question[:12000]},
        ],
        max_tokens=700,
        temperature=0.2,
        timeout=timeout,
    )
    content = response.choices[0].message.content if response.choices else ""
    return content.strip() if isinstance(content, str) else ""


async def review_answer(
    client: Any, question: str, draft: str, model: str, timeout: float
) -> str:
    response = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": (
                "You are an independent quality reviewer. Check the draft against "
                "the user's request for correctness, completeness, security, and "
                "unsupported claims. Fix concrete defects. Return only the improved "
                "final answer in the user's language. Preserve useful code and details."
            )},
            {"role": "user", "content": (
                "USER REQUEST:\n" + question[:10000] +
                "\n\nDRAFT TO REVIEW:\n" + draft[:18000]
            )},
        ],
        max_tokens=6000,
        temperature=0.1,
        timeout=timeout,
    )
    content = response.choices[0].message.content if response.choices else ""
    return content.strip() if isinstance(content, str) else ""
