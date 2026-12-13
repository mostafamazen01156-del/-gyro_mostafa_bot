"""Image features for MOSTAFA AI.

Vision analysis uses the existing OpenRouter credential. Image enhancement and PDF
conversion run locally; no separate OpenAI key is required.
"""
import asyncio
import base64
import logging
import mimetypes
import os
import tempfile
import uuid
from pathlib import Path

from openai import AsyncOpenAI, OpenAIError
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CallbackQueryHandler, ContextTypes, MessageHandler, filters

from config import OPENROUTER_API_KEY, AI_MODEL

logger = logging.getLogger("MOSTAFA_AI.images")
MAX_IMAGE_BYTES = 10 * 1024 * 1024
# Prefer a dedicated vision model; the general chat router may return a text-only model.
IMAGE_MODEL = (
    os.getenv("IMAGE_MODEL", "").strip()
    or os.getenv("AI_VISION_MODEL", "").strip()
    or "nvidia/nemotron-3.5-super-vl:free"
)
client = AsyncOpenAI(
    api_key=OPENROUTER_API_KEY,
    base_url="https://openrouter.ai/api/v1",
    timeout=90,
    max_retries=1,
)
# Optional independent fallback. It stays disabled until GEMINI_API_KEY is set.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_IMAGE_MODEL = os.getenv("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-lite").strip()
gemini_client = (
    AsyncOpenAI(
        api_key=GEMINI_API_KEY,
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        timeout=90,
        max_retries=0,
    )
    if GEMINI_API_KEY else None
)
IMAGE_DIR = Path(tempfile.gettempdir()) / "mostafa_ai_images"


class VisionFallbackError(Exception):
    """Both the primary vision provider and its optional fallback failed."""


def _vision_provider_error_message(exc: OpenAIError) -> str:
    """Return a useful, non-sensitive explanation for common OpenRouter failures."""
    status = getattr(exc, "status_code", None)
    code = getattr(exc, "code", None)
    detail = f"status={status} code={code} model={IMAGE_MODEL}"
    logger.warning("Vision provider error: %s (%s)", type(exc).__name__, detail)

    raw_message = str(exc).lower()
    if status == 429:
        if any(term in raw_message for term in (
            "daily", "per day", "quota", "credits", "free-models-per-day",
            "limit exceeded",
        )):
            return (
                "وصلنا للحد اليومي المجاني لتحليل الصور من مزود الذكاء الاصطناعي. "
                "جرّب بعد تجدد الحصة؛ مش محتاج تدفع أو تضيف مفتاح جديد."
            )
        return (
            "مزود تحليل الصور عليه ضغط أو وصل لحد الطلبات المؤقت. "
            "استنى دقيقة وجرب تاني؛ إعادة المحاولة تلقائيًا ممكن تستهلك نفس الحصة."
        )
    if status in (400, 404, 422):
        return (
            "مزود OpenRouter رفض طلب الصورة أو النموذج المحدد. "
            "غالبًا إعداد IMAGE_MODEL غير متوافق مع الرؤية أو النموذج غير متاح حاليًا."
        )
    if status in (401, 403):
        return (
            "OpenRouter رفض صلاحية الوصول. راجع صلاحية مفتاح OPENROUTER_API_KEY "
            "من إعدادات الاستضافة، من غير ما تبعته في المحادثة."
        )
    if status and status >= 500:
        return "خدمة نموذج الرؤية عند المزود فيها عطل مؤقت. جرّب بعد شوية."
    return "تعذر تحليل الصورة من OpenRouter حاليًا. جرّب لاحقًا أو راجع سجل الخطأ."


def _load_image(path: str) -> Image.Image:
    image = Image.open(path)
    image = ImageOps.exif_transpose(image)
    image.load()
    if image.width * image.height > 25_000_000:
        raise ValueError("أبعاد الصورة كبيرة جدًا. ابعت صورة أصغر.")
    return image


def _save_upload(user_id: int, data: bytes, filename: str) -> str:
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError("حجم الصورة أكبر من 10 ميجابايت.")
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    user_dir = IMAGE_DIR / str(user_id)
    user_dir.mkdir(parents=True, exist_ok=True)
    # Keep only the latest image for this user's current session.
    for old in user_dir.glob("image_*"):
        try:
            old.unlink()
        except OSError:
            logger.warning("Could not remove an old temporary image")
    try:
        with Image.open(__import__("io").BytesIO(data)) as probe:
            fmt = (probe.format or "").upper()
            if fmt not in {"JPEG", "PNG", "WEBP"}:
                raise ValueError("الصيغ المدعومة: JPG وPNG وWEBP فقط.")
            probe.verify()
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("ملف الصورة تالف أو غير صالح.") from exc
    suffix = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}[fmt]
    path = user_dir / f"image_{uuid.uuid4().hex}{suffix}"
    path.write_bytes(data)
    return str(path)


def _mime_for(path: str) -> str:
    return mimetypes.guess_type(path)[0] or "image/jpeg"


def _build_vision_prompt(question: str | None = None, previous_analysis: str | None = None) -> str:
    prompt = (
        "أنت مساعد MOSTAFA AI. افحص الصورة فعليًا ولا تخمّن تفاصيل غير واضحة. "
        "اقرأ النصوص الظاهرة بدقة. إذا كانت الصورة خطأً تقنيًا أو شاشة برنامج أو كودًا، "
        "حدد ما يظهر من رسالة الخطأ والسبب المحتمل، وافصل بين المؤكد والمحتمل. "
        "اذكر اسم الملف أو رقم السطر فقط إذا كان ظاهرًا فعلًا. "
        "اشرح الحل بصورة عملية، لكن ابدأ بخطوة واحدة آمنة وواضحة واطلب من المستخدم "
        "إرسال النتيجة أو لقطة الشاشة التالية قبل الانتقال للخطوة التالية. "
        "لا تخترع نتائج تشغيل، ولا تطلب مفاتيح API أو كلمات مرور أو ملفات .env؛ "
        "نبّه المستخدم لإخفاء الأسرار. إذا كانت الصورة غير تقنية، صفها ونفّذ طلب المستخدم. "
        "اكتب بالعربية المصرية الواضحة، ونظّم الرد إلى: ما الذي يظهر، السبب أو الاحتمالات، "
        "والخطوة التالية. لا تدّعِ أنك شغّلت الكود أو أصلحت الجهاز."
    )
    if previous_analysis:
        prompt += (
            "\n\nالتحليل السابق لنفس المشكلة (سياق للمقارنة وليس حقيقة مؤكدة):\n"
            + previous_analysis[-5000:]
        )
    if question:
        prompt += "\n\nرسالة المستخدم أو نتيجة الخطوة السابقة:\n" + question[:3000]
    return prompt


async def analyze_image(
    path: str,
    question: str | None = None,
    previous_analysis: str | None = None,
) -> str:
    image_data = Path(path).read_bytes()
    encoded = base64.b64encode(image_data).decode("ascii")
    prompt = _build_vision_prompt(question, previous_analysis)
    messages = [{
        "role": "user",
        "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {
                "url": f"data:{_mime_for(path)};base64,{encoded}"
            }},
        ],
    }]
    try:
        response = await client.chat.completions.create(
            model=IMAGE_MODEL,
            messages=messages,
            max_tokens=1000,
        )
    except OpenAIError as primary_exc:
        raw_message = str(primary_exc).lower()
        is_daily_limit = (
            getattr(primary_exc, "status_code", None) == 429
            and any(term in raw_message for term in (
                "daily", "per day", "quota", "credits", "free-models-per-day",
                "limit exceeded",
            ))
        )
        if not (is_daily_limit and gemini_client):
            raise
        try:
            logger.info("OpenRouter daily free quota reached; trying configured Gemini vision fallback")
            response = await gemini_client.chat.completions.create(
                model=GEMINI_IMAGE_MODEL,
                messages=messages,
                max_tokens=1000,
            )
        except OpenAIError as fallback_exc:
            logger.warning(
                "Gemini vision fallback failed: %s status=%s code=%s model=%s",
                type(fallback_exc).__name__,
                getattr(fallback_exc, "status_code", None),
                getattr(fallback_exc, "code", None),
                GEMINI_IMAGE_MODEL,
            )
            raise VisionFallbackError(
                "حصة OpenRouter المجانية انتهت، وحاولت المزود الاحتياطي Gemini لكنه لم ينجح. "
                "راجع إعداد GEMINI_API_KEY وسجل Railway؛ لم يتم استخدام أي خدمة مدفوعة عمدًا."
            ) from fallback_exc
    answer = response.choices[0].message.content if response.choices else None
    if not isinstance(answer, str) or not answer.strip():
        return "مش قادر أقرأ الصورة حاليًا. جرّب تاني أو راجع إعداد IMAGE_MODEL."
    return answer.strip()


def enhance_image_sync(path: str) -> str:
    """Gentle, non-generative enhancement; does not synthesize facial details."""
    image = _load_image(path).convert("RGB")
    image = ImageEnhance.Color(image).enhance(1.03)
    image = ImageEnhance.Contrast(image).enhance(1.07)
    image = ImageEnhance.Brightness(image).enhance(1.03)
    image = image.filter(ImageFilter.MedianFilter(size=3))
    image = image.filter(ImageFilter.UnsharpMask(radius=1.2, percent=115, threshold=3))
    output = Path(path).with_name(Path(path).stem + "_enhanced.jpg")
    image.save(output, "JPEG", quality=94, optimize=True)
    return str(output)


def image_to_pdf_sync(path: str) -> str:
    image = _load_image(path).convert("RGB")
    output = Path(path).with_name(Path(path).stem + ".pdf")
    image.save(output, "PDF", resolution=200.0)
    return str(output)


def image_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✨ تقوية الصورة", callback_data="image:enhance"),
            InlineKeyboardButton("📄 تحويل PDF", callback_data="image:pdf"),
        ],
        [InlineKeyboardButton("🔍 قراءة الصورة بالتفصيل", callback_data="image:read")],
    ])


async def _send_analysis(
    message,
    path: str,
    question: str | None = None,
    context: ContextTypes.DEFAULT_TYPE | None = None,
):
    status = await message.reply_text("🔍 بفحص الصورة وبقرأ النصوص...")
    try:
        previous = context.user_data.get("_cart3r_last_vision_analysis") if context else None
        answer = await analyze_image(path, question, previous)
        if context:
            context.user_data["_cart3r_last_vision_analysis"] = answer
        await status.edit_text(answer[:4000])
    except VisionFallbackError as exc:
        await status.edit_text(str(exc))
    except OpenAIError as exc:
        await status.edit_text(_vision_provider_error_message(exc))
    except Exception:
        logger.exception("Image analysis failed")
        await status.edit_text("حصل خطأ أثناء قراءة الصورة. جرّب صورة تانية.")


async def handle_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user
    if not message or not user:
        return
    telegram_file = None
    filename = "upload"
    if message.photo:
        telegram_file = await message.photo[-1].get_file()
        filename = "photo.jpg"
    elif message.document and (message.document.mime_type or "").startswith("image/"):
        telegram_file = await message.document.get_file()
        filename = message.document.file_name or "upload"
    if telegram_file is None:
        return
    status = await message.reply_text("📥 استلمت الصورة، جاري تجهيزها...")
    try:
        payload = await telegram_file.download_as_bytearray()
        path = _save_upload(user.id, bytes(payload), filename)
        context.user_data["last_image"] = path
        await status.edit_text(
            "✅ الصورة جاهزة يا boss man. أقدر أوصفها وأقرأ النصوص، "
            "وأقويها أو أحولها PDF من الأزرار دي.",
            reply_markup=image_keyboard(),
        )
        # Analyze every uploaded image immediately; a caption becomes the
        # analysis instruction (for example, "translate the text").
        question = message.caption.strip() if message.caption and message.caption.strip() else None
        await _send_analysis(message, path, question, context)
    except ValueError as exc:
        await status.edit_text(str(exc))
    except Exception:
        logger.exception("Image upload failed")
        await status.edit_text("تعذر تجهيز الصورة. تأكد إنها صورة سليمة وحاول تاني.")


async def image_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not query:
        return
    await query.answer()
    path = context.user_data.get("last_image")
    if not path or not Path(path).is_file():
        await query.message.reply_text("ابعت الصورة من جديد الأول.")
        return
    action = (query.data or "").split(":", 1)[-1]
    status = await query.message.reply_text("⏳ جاري التنفيذ...")
    try:
        if action == "read":
            answer = await analyze_image(
                path,
                previous_analysis=context.user_data.get("_cart3r_last_vision_analysis"),
            )
            context.user_data["_cart3r_last_vision_analysis"] = answer
            await status.edit_text(answer[:4000])
        elif action == "enhance":
            output = await asyncio.to_thread(enhance_image_sync, path)
            with open(output, "rb") as photo:
                await query.message.reply_photo(
                    photo=photo,
                    caption="✨ تم تحسين الإضاءة والتباين والحدة بفلترة محلية. "
                    "النتيجة ليست تعديلًا توليديًا، وقد تختلف حسب الصورة.",
                )
            await status.delete()
        elif action == "pdf":
            output = await asyncio.to_thread(image_to_pdf_sync, path)
            with open(output, "rb") as document:
                await query.message.reply_document(
                    document=document,
                    filename=Path(output).name,
                    caption="📄 ملف PDF جاهز.",
                )
            await status.delete()
        else:
            await status.edit_text("الاختيار ده مش معروف.")
    except VisionFallbackError as exc:
        await status.edit_text(str(exc))
    except OpenAIError as exc:
        await status.edit_text(_vision_provider_error_message(exc))
    except Exception:
        logger.exception("Image action failed")
        await status.edit_text("حصل خطأ أثناء تنفيذ العملية. جرّب تاني.")


async def try_handle_image_text(update: Update, context: ContextTypes.DEFAULT_TYPE, text: str) -> bool:
    """Handle image-specific follow-up text; return False for ordinary chat."""
    path = context.user_data.get("last_image")
    if not path or not Path(path).is_file():
        return False
    normalized = text.casefold()
    pdf_terms = ("pdf", "بي دي اف", "حولها ملف", "حوّلها ملف", "حول الصورة لملف")
    enhance_terms = ("قوي الصورة", "قوّي الصورة", "تقوية الصورة", "حسن الصورة",
                    "حسّن الصورة", "وضح الصورة", "زود الوضوح", "enhance", "تحسين الصورة")
    read_terms = ("اقرأ الصورة", "اقرا الصورة", "حلل الصورة", "حلّل الصورة",
                  "استخرج النص", "ترجم النص اللي في الصورة", "ترجم الصورة")
    if any(term in normalized for term in pdf_terms):
        output = await asyncio.to_thread(image_to_pdf_sync, path)
        with open(output, "rb") as document:
            await update.effective_message.reply_document(
                document=document, filename=Path(output).name, caption="📄 ملف PDF جاهز."
            )
        return True
    if any(term in normalized for term in enhance_terms):
        output = await asyncio.to_thread(enhance_image_sync, path)
        with open(output, "rb") as photo:
            await update.effective_message.reply_photo(
                photo=photo, caption="✨ تم تحسين الصورة محليًا دون توليد ملامح جديدة."
            )
        return True
    if any(term in normalized for term in read_terms):
        question = None
        if "ترجم" in normalized or "translate" in normalized:
            question = (
                "اقرأ النص الظاهر في الصورة حرفيًا، ثم ترجمه حسب اللغة المطلوبة في رسالة المستخدم. "
                "لو لم يحدد لغة، ترجم إلى العربية المصرية. اذكر النص الأصلي والترجمة كلٌ في قسم منفصل. "
                f"طلب المستخدم: {text}"
            )
        await _send_analysis(update.effective_message, path, question, context)
        return True

    continuation_terms = (
        "عملت كده", "عملت كدا", "نفذت", "لسه", "مش نافع", "مانفعش",
        "ما نفعش", "ظهرلي", "طلعلي", "طلع", "كمل", "تمام", "نجح",
        "فشل", "نفس المشكلة", "اتحلت", "اشتغل", "لم يعمل", "did that",
        "still", "doesn't work", "didn't work", "next step",
    )
    previous = context.user_data.get("_cart3r_last_vision_analysis")
    if previous and any(term in normalized for term in continuation_terms):
        await _send_analysis(update.effective_message, path, text, context)
        return True

    # Generative object removal/background replacement is intentionally not faked.
    edit_terms = ("امسح", "احذف", "شيل الشخص", "غير الخلفية", "بدل الخلفية",
                  "remove ", "erase ", "change background")
    if any(term in normalized for term in edit_terms):
        await update.effective_message.reply_text(
            "أقدر حاليًا أقرأ الصورة وأحسنها محليًا وأحولها PDF. "
            "إزالة الأشخاص أو تغيير الخلفية بتعديل توليدي غير مفعّل في النسخة دي، "
            "ومش هادّعي إني نفذته."
        )
        return True
    return False


def register_image_handlers(application: Application):
    application.add_handler(
        MessageHandler(filters.PHOTO | filters.Document.IMAGE, handle_image)
    )
    application.add_handler(
        CallbackQueryHandler(image_callback, pattern=r"^image:")
    )
