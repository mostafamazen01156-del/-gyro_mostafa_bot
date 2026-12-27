"""Remote, bounded code execution through a separately isolated Piston-compatible runner.

The Telegram bot never executes submitted code in its own process. Configure
CODE_RUNNER_URL to a private Piston-compatible service whose sandbox has network
access disabled and per-job CPU/memory/process limits enabled.
"""
import asyncio
import os
import re
import time
from urllib.parse import urljoin, urlparse

import httpx
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

MAX_SOURCE_BYTES = 32_000
MAX_STDOUT_CHARS = 3_500
RUN_TIMEOUT_SECONDS = 8
_REQUEST_TIMEOUT_SECONDS = 15
_USER_COOLDOWN_SECONDS = 10
_LAST_RUN = {}

LANGUAGE_ALIASES = {
    "python": "python",
    "py": "python",
    "javascript": "javascript",
    "js": "javascript",
    "node": "javascript",
    "bash": "bash",
    "sh": "bash",
    "shell": "bash",
}


class RunnerError(RuntimeError):
    pass


def _runner_base_url():
    raw = os.getenv("CODE_RUNNER_URL", "").strip()
    if not raw:
        raise RunnerError(
            "مشغل الأكواد الخارجي غير مُعدّ. يلزم ضبط CODE_RUNNER_URL لخدمة "
            "Piston معزولة؛ لن أشغّل الكود داخل عملية البوت."
        )
    parsed = urlparse(raw)
    if parsed.scheme != "https" and parsed.hostname not in {"localhost", "127.0.0.1"} and not (parsed.scheme == "http" and (parsed.hostname or "").endswith(".railway.internal")):
        raise RunnerError("عنوان مشغل الأكواد يجب أن يستخدم HTTPS.")
    if not parsed.netloc:
        raise RunnerError("عنوان CODE_RUNNER_URL غير صالح.")
    return raw.rstrip("/") + "/"


def _extract_source(message_text):
    parts = (message_text or "").split(maxsplit=2)
    if len(parts) < 3:
        raise RunnerError(
            "الاستخدام: /run python ثم مسافة ثم الكود. "
            "مثال: /run python print('Hello')"
        )
    language = LANGUAGE_ALIASES.get(parts[1].lower())
    if not language:
        raise RunnerError("اللغات المدعومة: Python وJavaScript وBash.")
    source = parts[2].strip()
    source = re.sub(r"^\x60{3}(?:python|py|javascript|js|bash|sh)?\s*", "", source, flags=re.I)
    source = re.sub(r"\s*\x60{3}$", "", source)
    if not source:
        raise RunnerError("الكود فارغ.")
    if len(source.encode("utf-8")) > MAX_SOURCE_BYTES:
        raise RunnerError("حجم الكود أكبر من 32KB.")
    return language, source


async def _request_headers():
    token = os.getenv("CODE_RUNNER_TOKEN", "").strip()
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    return headers


async def _get_runtime(client, base_url, language, headers):
    response = await client.get(urljoin(base_url, "api/v2/runtimes"), headers=headers)
    response.raise_for_status()
    runtimes = response.json()
    candidates = [item for item in runtimes if item.get("language") == language]
    if not candidates:
        raise RunnerError("مشغل الأكواد لا يعلن دعم اللغة المطلوبة.")
    return candidates[0].get("version")


async def execute_code(language, source):
    base_url = _runner_base_url()
    headers = await _request_headers()
    timeout = httpx.Timeout(_REQUEST_TIMEOUT_SECONDS, connect=5.0)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
        version = await _get_runtime(client, base_url, language, headers)
        if not version:
            raise RunnerError("لم يُرجع مشغل الأكواد إصدار Runtime صالحًا.")
        payload = {
            "language": language,
            "version": version,
            "files": [{"name": "main", "content": source}],
            "stdin": "",
            "args": [],
            "compile_timeout": 8_000,
            "run_timeout": RUN_TIMEOUT_SECONDS * 1_000,
            "compile_memory_limit": 128_000_000,
            "run_memory_limit": 128_000_000,
        }
        response = await client.post(
            urljoin(base_url, "api/v2/execute"),
            json=payload,
            headers=headers,
        )
        response.raise_for_status()
        result = response.json()
    run = result.get("run") or {}
    compile_result = result.get("compile") or {}
    stdout = (run.get("stdout") or "")[:MAX_STDOUT_CHARS]
    stderr = (run.get("stderr") or "")[:MAX_STDOUT_CHARS]
    compile_stderr = (compile_result.get("stderr") or "")[:MAX_STDOUT_CHARS]
    return {
        "stdout": stdout,
        "stderr": stderr,
        "compile_stderr": compile_stderr,
        "code": run.get("code"),
        "signal": run.get("signal"),
        "status": run.get("status"),
        "language": language,
        "version": version,
    }


async def run_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user
    if not message or not user:
        return
    now = time.monotonic()
    previous = _LAST_RUN.get(user.id, 0)
    if now - previous < _USER_COOLDOWN_SECONDS:
        await message.reply_text("⏳ استنى 10 ثواني بين كل عملية تشغيل.")
        return
    try:
        language, source = _extract_source(message.text or "")
        _LAST_RUN[user.id] = now
        status_message = await message.reply_text("🧪 ببعت الكود لمشغل التنفيذ المعزول...")
        result = await execute_code(language, source)
        output = result["stdout"] or "(لا يوجد stdout)"
        error = result["compile_stderr"] or result["stderr"]
        parts = [
            "🧪 CODE RUNNER — نتيجة تنفيذ فعلية",
            f"Language: {result['language']} {result['version']}",
            f"Exit code: {result['code']}",
            f"Status: {result['status'] or 'completed'}",
            "",
            "STDOUT:",
            output,
        ]
        if error:
            parts.extend(["", "STDERR:", error])
        report = "\n".join(parts)
        await status_message.edit_text(report[:3900])
    except RunnerError as exc:
        await message.reply_text("⚠️ " + str(exc)[:1500])
    except httpx.HTTPStatusError as exc:
        logger_message = f"HTTP {exc.response.status_code}"
        await message.reply_text("❌ مشغل الأكواد رفض الطلب: " + logger_message)
    except (httpx.TimeoutException, httpx.RequestError):
        await message.reply_text("❌ مشغل الأكواد لم يستجب في الوقت المحدد.")
    except Exception:
        await message.reply_text("❌ فشل تنفيذ الطلب. راجع سجلات خدمة مشغل الأكواد.")


async def run_file_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user
    document = message.document if message else None
    if not message or not user or not document:
        return
    filename = (document.file_name or "").lower()
    extension_languages = {
        ".py": "python",
        ".js": "javascript",
        ".mjs": "javascript",
        ".sh": "bash",
        ".bash": "bash",
    }
    extension = os.path.splitext(filename)[1]
    language = extension_languages.get(extension)
    if not language:
        await message.reply_text("امتدادات التشغيل المدعومة: .py و.js و.mjs و.sh و.bash")
        return
    if document.file_size and document.file_size > MAX_SOURCE_BYTES:
        await message.reply_text("حجم السكربت أكبر من 32KB.")
        return
    now = time.monotonic()
    if now - _LAST_RUN.get(user.id, 0) < _USER_COOLDOWN_SECONDS:
        await message.reply_text("⏳ استنى 10 ثواني بين كل عملية تشغيل.")
        return
    try:
        _LAST_RUN[user.id] = now
        status_message = await message.reply_text("🧪 بفحص ملف السكربت وببعته لمشغل التنفيذ المعزول...")
        telegram_file = await context.bot.get_file(document.file_id)
        raw = bytes(await telegram_file.download_as_bytearray())
        if len(raw) > MAX_SOURCE_BYTES:
            raise RunnerError("حجم السكربت أكبر من 32KB.")
        try:
            source = raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise RunnerError("الملف لازم يكون نص UTF-8.") from exc
        result = await execute_code(language, source)
        output = result["stdout"] or "(لا يوجد stdout)"
        error = result["compile_stderr"] or result["stderr"]
        report = [
            "🧪 CODE RUNNER — تشغيل ملف فعلي",
            f"File: {document.file_name or 'script'}",
            f"Runtime: {language} {result['version']}",
            f"Exit code: {result['code']}",
            f"Status: {result['status'] or 'completed'}",
            "",
            "STDOUT:",
            output,
        ]
        if error:
            report.extend(["", "STDERR:", error])
        await status_message.edit_text("\n".join(report)[:3900])
    except RunnerError as exc:
        await message.reply_text("⚠️ " + str(exc)[:1500])
    except (httpx.TimeoutException, httpx.RequestError):
        await message.reply_text("❌ مشغل الأكواد لم يستجب في الوقت المحدد.")
    except Exception:
        await message.reply_text("❌ فشل تشغيل الملف. راجع سجلات خدمة مشغل الأكواد.")


async def runtimes_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    if not message:
        return
    try:
        base_url = _runner_base_url()
        async with httpx.AsyncClient(timeout=8.0, follow_redirects=False) as client:
            response = await client.get(
                urljoin(base_url, "api/v2/runtimes"),
                headers=await _request_headers(),
            )
            response.raise_for_status()
            items = response.json()
        languages = sorted({item.get("language", "") for item in items if item.get("language")})
        await message.reply_text("🧰 اللغات المتاحة فعليًا في المشغل:\n" + "\n".join("• " + x for x in languages[:50]))
    except Exception:
        await message.reply_text("⚠️ مشغل الأكواد غير متاح أو غير مُعدّ حاليًا.")


def register_code_runner(application: Application):
    from telegram.ext import MessageHandler, filters
    owner = os.getenv("OWNER_ID", "").strip()
    owner_only = filters.User(user_id=[int(owner)] if owner.isdigit() else [])
    application.add_handler(CommandHandler("run", run_command, filters=owner_only))
    application.add_handler(CommandHandler("runtimes", runtimes_command))
    application.add_handler(MessageHandler(owner_only & (filters.Document.FileExtension("py") | filters.Document.FileExtension("js") | filters.Document.FileExtension("sh") | (filters.Document.ALL & filters.CaptionRegex(r"^/runfile(?:@\w+)?(?:\s|$)"))), run_file_command))
