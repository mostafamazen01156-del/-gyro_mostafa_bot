import asyncio
import base64
import hashlib
import io
import logging
import os
import sqlite3
from contextlib import closing

import requests
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

logger = logging.getLogger("MOSTAFA_AI.images")

CACHE_DB = os.getenv("IMAGE_CACHE_DB", "image_cache.db").strip() or "image_cache.db"
MAX_SIZE = 1024
JPEG_QUALITY = 80
_cache_ready = False


class QuotaExceeded(Exception):
    pass


PROVIDERS = [
    {
        "name": "custom",
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "key_env": "IMAGE_API_KEY",
        "model": "qwen/qwen3.8-27b",
    },
    {
        "name": "gemini",
        "url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        "key_env": "GEMINI_API_KEY",
        "model": "gemini-3.5-flash-lite",
    },
    {
        "name": "groq",
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "key_env": "GROQ_API_KEY",
        "model": "qwen/qwen3.8-27b",
    },
]


def init_cache():
    global _cache_ready
    if _cache_ready:
        return

    with closing(sqlite3.connect(CACHE_DB, timeout=30)) as conn:
        with conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA busy_timeout=30000")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS image_cache (
                    cache_key TEXT PRIMARY KEY,
                    prompt TEXT NOT NULL,
                    result TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
    _cache_ready = True


def get_cached(cache_key):
    init_cache()
    with closing(sqlite3.connect(CACHE_DB, timeout=30)) as conn:
        row = conn.execute(
            "SELECT result FROM image_cache WHERE cache_key = ?",
            (cache_key,),
        ).fetchone()
    return row[0] if row else None


def set_cached(cache_key, prompt, result):
    init_cache()
    with closing(sqlite3.connect(CACHE_DB, timeout=30)) as conn:
        with conn:
            conn.execute(
                "INSERT OR REPLACE INTO image_cache (cache_key, prompt, result) VALUES (?, ?, ?)",
                (cache_key, prompt, result),
            )


def prepare_image(image_bytes: bytes) -> bytes:
    try:
        with Image.open(io.BytesIO(image_bytes)) as source:
            img = ImageOps.exif_transpose(source)
            if img.mode in ("RGBA", "LA", "P"):
                rgba = img.convert("RGBA")
                background = Image.new("RGB", rgba.size, (255, 255, 255))
                background.paste(rgba, mask=rgba.getchannel("A"))
                img = background
            else:
                img = img.convert("RGB")

            img.thumbnail((MAX_SIZE, MAX_SIZE))
            out = io.BytesIO()
            img.save(out, format="JPEG", quality=JPEG_QUALITY, optimize=True)
            return out.getvalue()
    except Exception as exc:
        raise ValueError("صيغة الصورة غير مدعومة أو الملف تالف.") from exc


def call_provider(provider, prepared_bytes: bytes, prompt: str):
    api_key = os.getenv(provider["key_env"], "").strip()
    if not api_key:
        return None

    prefix = provider["name"].upper()
    url = (os.getenv(prefix + "_BASE_URL") or provider["url"]).strip()
    model = (os.getenv(prefix + "_MODEL") or provider["model"]).strip()
    if not url or not model:
        logger.error("[%s] missing URL or model configuration", provider["name"])
        return None

    b64 = base64.b64encode(prepared_bytes).decode("utf-8")
    payload = {
        "model": model,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
            ],
        }],
        "temperature": 0.2,
    }

    response = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=60,
    )

    if response.status_code == 429:
        logger.warning("[%s] provider returned 429: %s", provider["name"], response.text[:500])
        raise QuotaExceeded(provider["name"])

    if response.status_code >= 400:
        logger.error(
            "[%s] HTTP %s: %s",
            provider["name"],
            response.status_code,
            response.text[:500],
        )
        return None

    data = response.json()
    choices = data.get("choices") or []
    if not choices:
        logger.error("[%s] response has no choices: %s", provider["name"], data)
        return None

    content = choices[0].get("message", {}).get("content", "")
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict):
                parts.append(part.get("text", ""))
            elif isinstance(part, str):
                parts.append(part)
        content = "\n".join(parts)

    result = str(content).strip()
    return result or None


def local_ocr_fallback(image_bytes: bytes):
    try:
        import pytesseract
        with Image.open(io.BytesIO(image_bytes)) as img:
            text = pytesseract.image_to_string(img, lang="ara+eng").strip()
        return text or None
    except Exception as exc:
        logger.warning("Local OCR unavailable: %s", exc)
        return None


def analyze_image(
    image_bytes: bytes,
    prompt: str = "صِف الصورة بالتفصيل وحل أي محتوى موجود فيها",
):
    if not image_bytes:
        return "الصورة فاضية، ابعت صورة تاني يا boss man."

    try:
        prepared = prepare_image(image_bytes)
    except ValueError as exc:
        return str(exc)

    cache_key = hashlib.sha256(
        prepared + b"||" + prompt.encode("utf-8")
    ).hexdigest()

    cached = get_cached(cache_key)
    if cached:
        return cached

    seen = set()
    configured_count = 0
    quota_count = 0
    for provider in PROVIDERS:
        api_key = os.getenv(provider["key_env"], "").strip()
        if not api_key:
            continue

        prefix = provider["name"].upper()
        url = (os.getenv(prefix + "_BASE_URL") or provider["url"]).strip()
        model = (os.getenv(prefix + "_MODEL") or provider["model"]).strip()
        signature = (url, model, api_key)
        if signature in seen:
            continue
        seen.add(signature)
        configured_count += 1

        try:
            result = call_provider(provider, prepared, prompt)
            if result:
                set_cached(cache_key, prompt, result)
                return result
        except QuotaExceeded:
            quota_count += 1
        except requests.RequestException:
            logger.exception("[%s] network request failed", provider["name"])
        except Exception:
            logger.exception("[%s] unexpected image provider error", provider["name"])

    ocr_text = local_ocr_fallback(prepared)
    if ocr_text:
        return (
            "تعذر تحليل الصورة بالذكاء الاصطناعي، لكن قدرت أقرأ النص محلياً "
            "من الصورة بدون استهلاك حصة:\n\n" + ocr_text
        )

    if configured_count == 0:
        return (
            "مفيش مزود تحليل صور متضبط. أضف IMAGE_API_KEY أو GEMINI_API_KEY "
            "أو GROQ_API_KEY في متغيرات الاستضافة."
        )
    if quota_count == configured_count:
        return (
            "كل مزودي الصور المتاحين رجعوا 429 (حد طلبات/حصة). "
            "جرّب بعد تجدد الحصة. لو OCR المحلي مش شغال، ثبّت Tesseract وحزم اللغة العربية والإنجليزية."
        )
    return (
        "تعذر تحليل الصورة من مزود الذكاء الاصطناعي. راجع سجل Railway؛ "
        "401 غالباً مفتاح غير صحيح، و404 غالباً رابط أو اسم موديل غير صحيح، و429 حد طلبات."
    )


async def analyze_image_async(image_bytes: bytes, prompt: str = "صِف الصورة بالتفصيل وحل أي محتوى موجود فيها"):
    return await asyncio.to_thread(analyze_image, image_bytes, prompt)


# Local edits are deliberately limited to deterministic Pillow operations.
# They run on the bot host and do not require a paid image-generation API.
IMAGE_EDIT_HINTS = (
    "عدل الصورة", "عدّل الصورة", "تعديل الصورة", "اعمل تعديل", "عدلي", "عدللي",
    "ظبط الصورة", "حسن الصورة", "حسّن الصورة", "حسن جودة", "حسّن جودة",
    "قوي الصورة", "قوّي الصورة", "صلح الصورة", "صلحلي", "اصلح الصورة", "أصلح الصورة",
    "امسح", "احذف", "شيل", "إزالة", "ازالة", "غير الخلفية", "غيّر الصورة", "خلي الصورة", "خلّي الصورة", "ضيف", "أضف", "حطلي", "بدل",
    "غيّر الخلفية", "بدل الخلفية", "استبدل الخلفية", "لف الصورة", "دوّر الصورة",
    "دور الصورة", "اقلب الصورة", "اعكس الصورة", "ابيض واسود", "أبيض وأسود",
    "اسود وابيض", "زود الاضاءة", "زود الإضاءة", "افتح الصورة", "غمق الصورة",
    "زود الوضوح", "وضح الصورة", " sharpen", "rotate", "flip", "grayscale",
    "black and white", "brightness", "contrast", "remove", "erase", "delete",
    "change the background", "edit the image", "enhance the image",
)


def is_image_edit_request(prompt: str) -> bool:
    text = (prompt or "").casefold()
    # Clear analysis/read requests must continue to the vision model.
    analysis_hints = ("حلل الصورة", "حللها", "اوصف الصورة", "صف الصورة", "اقرأ", "اقرا",
                      "اشرح الصورة", "describe the image", "analyze the image", "read the text")
    if any(hint in text for hint in analysis_hints):
        return False
    return any(hint in text for hint in IMAGE_EDIT_HINTS)


def edit_image_local(image_bytes: bytes, prompt: str):
    text = (prompt or "").casefold()
    try:
        with Image.open(io.BytesIO(image_bytes)) as source:
            img = ImageOps.exif_transpose(source).convert("RGB")

            if any(x in text for x in ("ابيض واسود", "أبيض وأسود", "اسود وابيض", "black and white", "grayscale")):
                img = ImageOps.grayscale(img).convert("RGB")
            elif any(x in text for x in ("لف الصورة", "دوّر الصورة", "دور الصورة", "rotate")):
                angle = 180 if any(x in text for x in ("180", "نص لفة", "نصف لفة")) else (90 if "90" in text else 270)
                img = img.rotate(angle, expand=True)
            elif any(x in text for x in ("اقلب الصورة", "اعكس الصورة", "flip")):
                img = ImageOps.mirror(img)
            elif any(x in text for x in ("زود الاضاءة", "زود الإضاءة", "افتح الصورة", "brightness")):
                img = ImageEnhance.Brightness(img).enhance(1.25)
            elif any(x in text for x in ("غمق الصورة", "قلل الاضاءة", "قلل الإضاءة", "darken")):
                img = ImageEnhance.Brightness(img).enhance(0.8)
            elif any(x in text for x in ("زود التباين", "contrast")):
                img = ImageEnhance.Contrast(img).enhance(1.25)
            elif any(x in text for x in ("زود الوضوح", "وضح الصورة", " sharpen", "sharpen")):
                img = img.filter(ImageFilter.UnsharpMask(radius=2, percent=140, threshold=3))
            else:
                return None

            output = io.BytesIO()
            img.save(output, format="JPEG", quality=92, optimize=True)
            output.seek(0)
            output.name = "mostafa_ai_edited.jpg"
            return output
    except Exception:
        logger.exception("Local image edit failed")
        return None


async def edit_image_local_async(image_bytes: bytes, prompt: str):
    return await asyncio.to_thread(edit_image_local, image_bytes, prompt)


init_cache()
