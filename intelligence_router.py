"""Lightweight task routing for MOSTAFA AI.

This module deliberately uses only the Python standard library. Optional specialist
models are configured through environment variables and always fall back to the
existing general/coding models.
"""
import os
from typing import Mapping, Optional

TASK_MODEL_ENV = {
    "security": "AI_SECURITY_MODEL",
    "research": "AI_RESEARCH_MODEL",
    "reasoning": "AI_REASONING_MODEL",
    "arabic": "AI_ARABIC_MODEL",
}

TASK_ALIASES = {
    "code": "coding",
    "debug": "coding",
    "optimize": "coding",
    "review": "coding",
    "build": "coding",
    "programming": "coding",
    "pentest": "security",
    "cybersecurity": "security",
    "web_search": "research",
    "analysis": "reasoning",
}

KEYWORDS = {
    "coding": (
        "python", "javascript", "typescript", "html", "css", "code", "coding",
        "program", "programming", "script", "debug", "error", "bug", "api",
        "database", "sql", "function", "class", "telegram bot", "discord bot",
        "كود", "برمجة", "برمج", "بوت", "بايثون", "جافاسكريبت", "سكريبت",
        "خطأ", "ايرور", "تصحيح", "مشكلة في الكود", "موقع", "تطبيق",
        "دالة", "قاعدة بيانات",
    ),
    "security": (
        "cybersecurity", "security audit", "vulnerability", "penetration test",
        "pentest", "secure", "threat model", "incident response", "اختراق",
        "أمن سيبراني", "امن سيبراني", "ثغرة", "ثغرات", "فحص أمني", "حماية",
    ),
    "research": (
        "research", "compare sources", "find sources", "latest papers",
        "بحث", "ابحث", "مصادر", "دراسات", "أبحاث",
    ),
    "reasoning": (
        "prove", "derive", "complex reasoning", "solve step by step",
        "برهان", "استنتج", "حلل منطقيا", "مسألة رياضية", "معادلة",
    ),
}

ARABIC_MARKERS = ("ا", "أ", "إ", "آ", "ب", "ت", "ث", "ج", "ح", "خ", "د", "ذ",
                  "ر", "ز", "س", "ش", "ص", "ض", "ط", "ظ", "ع", "غ", "ف", "ق",
                  "ك", "ل", "م", "ن", "ه", "و", "ي")


def classify_task(question: str, task_type: Optional[str] = None) -> str:
    """Return a stable task profile without making network calls."""
    explicit = (task_type or "").strip().lower()
    if explicit in TASK_ALIASES:
        return TASK_ALIASES[explicit]
    if explicit in {"coding", "security", "research", "reasoning", "arabic", "general"}:
        return explicit

    normalized = (question or "").casefold()
    for profile in ("security", "research", "reasoning", "coding"):
        if any(term in normalized for term in KEYWORDS[profile]):
            return profile
    if any(marker in normalized for marker in ARABIC_MARKERS):
        return "arabic"
    return "general"


def select_model(
    question: str,
    task_type: Optional[str],
    general_model: str,
    coding_model: str,
    environ: Optional[Mapping[str, str]] = None,
) -> str:
    """Select a configured specialist model, falling back safely to existing models."""
    env = os.environ if environ is None else environ
    profile = classify_task(question, task_type)

    if profile == "coding":
        return coding_model or general_model

    env_name = TASK_MODEL_ENV.get(profile)
    specialist = (env.get(env_name, "").strip() if env_name else "")
    return specialist or general_model
