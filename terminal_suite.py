"""Safe terminal-style utilities for MOSTAFA AI.

These are deliberately read-only or workspace-confined. Arbitrary shell/code
execution is not enabled in the Telegram process.
"""
import asyncio
import ipaddress
import json
import os
import re
import shutil
import socket
import ssl
import sqlite3
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

import requests
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

MAX_TEXT = 12000
WORKSPACE = Path(os.getenv("MOSTAFA_WORKSPACE", "./mostafa_workspace")).resolve()
SQLITE_LAB = Path(os.getenv("MOSTAFA_SQLITE_LAB", "./mostafa_sql_lab.db")).resolve()


def _public_addresses(host: str):
    try:
        records = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError(f"تعذر حل اسم النطاق: {exc}") from exc
    addresses = sorted({item[4][0] for item in records})
    if not addresses:
        raise ValueError("لم يتم العثور على عنوان IP.")
    for raw in addresses:
        ip = ipaddress.ip_address(raw)
        if not ip.is_global:
            raise ValueError("تم رفض عنوان خاص أو محلي لحماية السيرفر.")
    return addresses


def _safe_target(value: str):
    parsed = urlsplit(value if "://" in value else "https://" + value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("استخدم عنوان HTTP أو HTTPS صحيحًا.")
    if parsed.username or parsed.password:
        raise ValueError("بيانات تسجيل الدخول داخل الرابط غير مسموحة.")
    if parsed.port not in (None, 80, 443):
        raise ValueError("المنافذ المسموحة للفحص هي 80 و443 فقط.")
    host = parsed.hostname.encode("idna").decode("ascii")
    addresses = _public_addresses(host)
    return parsed, host, addresses


def _workspace_path(name: str):
    if not name or Path(name).is_absolute():
        raise ValueError("اكتب اسم ملف نسبي داخل مساحة العمل.")
    target = (WORKSPACE / name).resolve()
    if target != WORKSPACE and WORKSPACE not in target.parents:
        raise ValueError("المسار خارج مساحة العمل.")
    return target


async def terminal_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    if not msg:
        return
    await msg.reply_text(
        "💻 MOSTAFA AI — SAFE TERMINAL\n\n"
        "/dns DOMAIN — سجلات DNS وعناوين IP\n"
        "/ssl DOMAIN — فحص شهادة TLS\n"
        "/http URL — طلب HTTP آمن GET/HEAD\n"
        "/ipinfo IP — معلومات عنوان IP وReverse DNS\n"
        "/qr TEXT — إنشاء QR Code\n"
        "/json JSON — تنسيق والتحقق من JSON\\n"
        "/api URL — اختبار API بطلب GET للقراءة فقط\\n"
        "/workspace — عرض ملفات مساحة العمل\\n"
        "/workspace mkdir NAME — إنشاء مجلد\\n"
        "/workspace read NAME — قراءة ملف نصي\\n"
        "/workspace write NAME | TEXT — كتابة ملف نصي\\n"
        "/sql SELECT... — استعلام SELECT على قاعدة مختبر منفصلة\\n"
        "/archive — فحص ZIP مرفق مع تعليق /archive\\n"
        "/sandbox — حالة إعداد المشغل المعزول\\n"
        "/run python CODE — تشغيل كود عبر مشغل خارجي معزول\\n"
        "/runfile — تشغيل ملف سكربت مرفق مع تعليق /runfile\\n"
        "/runtimes — عرض اللغات المتاحة فعليًا في المشغل\\n\\n"
        "تنفيذ أوامر shell العشوائية وتشغيل كود المستخدم غير مفعّلين داخل البوت."
    )


async def dns_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    host = " ".join(context.args).strip().rstrip(".")
    if not msg:
        return
    if not host or len(host) > 253 or not re.fullmatch(r"[A-Za-z0-9.-]+", host):
        await msg.reply_text("الاستخدام: /dns example.com")
        return
    try:
        records = await asyncio.to_thread(socket.getaddrinfo, host, None, 0, socket.SOCK_STREAM)
        values = sorted({entry[4][0] for entry in records})
        await msg.reply_text("🌐 DNS LOOKUP\n" + host + "\n" + "\n".join("• " + x for x in values))
    except Exception as exc:
        await msg.reply_text("❌ فشل DNS lookup: " + str(exc)[:500])


async def ssl_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    host = " ".join(context.args).strip().split("/")[0].split(":")[0]
    if not msg:
        return
    if not host:
        await msg.reply_text("الاستخدام: /ssl example.com")
        return
    try:
        addresses = await asyncio.to_thread(_public_addresses, host)
        def inspect():
            ctx = ssl.create_default_context()
            with socket.create_connection((host, 443), timeout=8) as raw:
                with ctx.wrap_socket(raw, server_hostname=host) as conn:
                    cert = conn.getpeercert()
                    return conn.version(), cert.get("subject", ()), cert.get("issuer", ()), cert.get("notAfter", "غير متاح")
        version, subject, issuer, expires = await asyncio.to_thread(inspect)
        await msg.reply_text(
            "🔐 TLS CERTIFICATE\n"
            f"Host: {host}\nIPs: {', '.join(addresses)}\nTLS: {version}\n"
            f"Subject: {subject}\nIssuer: {issuer}\nExpires: {expires}"
        )
    except Exception as exc:
        await msg.reply_text("❌ تعذر فحص شهادة TLS: " + str(exc)[:500])


async def http_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    target = " ".join(context.args).strip()
    if not msg:
        return
    if not target:
        await msg.reply_text("الاستخدام: /http https://example.com")
        return
    try:
        parsed, host, addresses = await asyncio.to_thread(_safe_target, target)
        url = parsed.geturl()
        def fetch():
            response = requests.get(url, timeout=(5, 10), allow_redirects=False,
                                    stream=True, headers={"User-Agent": "MOSTAFA-AI-Safe-Inspector/1.0"})
            try:
                return response.status_code, dict(response.headers), response.url
            finally:
                response.close()
        status, headers, final_url = await asyncio.to_thread(fetch)
        selected = ("content-type", "content-length", "server", "cache-control", "strict-transport-security")
        details = "\n".join(f"{k}: {headers[k]}" for k in selected if k in headers)
        await msg.reply_text(
            f"🌐 HTTP INSPECTOR\nURL: {url}\nResolved: {', '.join(addresses)}\n"
            f"Status: {status}\nRedirect followed: no\n{details or 'No selected headers.'}"
        )
    except Exception as exc:
        await msg.reply_text("❌ تعذر فحص HTTP: " + str(exc)[:500])


async def ipinfo_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    raw = " ".join(context.args).strip()
    if not msg:
        return
    try:
        ip = ipaddress.ip_address(raw)
        if not ip.is_global:
            raise ValueError("الأمر يقبل عناوين IP عامة فقط.")
        try:
            reverse = await asyncio.to_thread(socket.gethostbyaddr, raw)
            hostname = reverse[0]
        except Exception:
            hostname = "غير متاح"
        await msg.reply_text(
            f"📍 IP INFO\nAddress: {ip}\nVersion: IPv{ip.version}\n"
            f"Public: {ip.is_global}\nReverse DNS: {hostname}\n"
            "ملاحظة: لا يتضمن هذا تحديد موقع جغرافي دقيق."
        )
    except ValueError as exc:
        await msg.reply_text("❌ " + str(exc) if str(exc) else "الاستخدام: /ipinfo 1.1.1.1")


async def qr_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    value = " ".join(context.args).strip()
    if not msg:
        return
    if not value or len(value) > 2000:
        await msg.reply_text("الاستخدام: /qr النص أو الرابط (حتى 2000 حرف)")
        return
    try:
        import qrcode
        image = await asyncio.to_thread(lambda: qrcode.make(value))
        from io import BytesIO
        output = BytesIO()
        image.save(output, format="PNG")
        output.seek(0)
        output.name = "mostafa_qr.png"
        await msg.reply_photo(output, caption="✅ QR Code جاهز")
    except ImportError:
        await msg.reply_text("ميزة QR تحتاج تثبيت حزمة qrcode[pil] من requirements.txt.")
    except Exception as exc:
        await msg.reply_text("❌ تعذر إنشاء QR: " + str(exc)[:300])


async def json_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    raw = " ".join(context.args).strip()
    if not msg:
        return
    if not raw:
        await msg.reply_text('مثال: /json {"name":"MOSTAFA","active":true}')
        return
    try:
        parsed = json.loads(raw)
        pretty = json.dumps(parsed, ensure_ascii=False, indent=2)
        if len(pretty) > 3900:
            pretty = pretty[:3800] + "\n... (truncated)"
        await msg.reply_text("✅ JSON صالح\n<pre>" + _html(pretty) + "</pre>", parse_mode="HTML")
    except json.JSONDecodeError as exc:
        await msg.reply_text(f"❌ JSON غير صالح: {exc.msg} — السطر {exc.lineno}، العمود {exc.colno}")


def _html(value: str):
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


async def workspace_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    raw = (msg.text or "").partition(" ")[2].strip() if msg else ""
    if not msg:
        return
    try:
        WORKSPACE.mkdir(parents=True, exist_ok=True)
        if not raw:
            entries = sorted(WORKSPACE.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
            lines = [("📁 " if p.is_dir() else "📄 ") + p.name for p in entries[:50]]
            await msg.reply_text("📂 WORKSPACE\n" + ("\n".join(lines) if lines else "المجلد فارغ."))
            return
        action, _, rest = raw.partition(" ")
        if action == "mkdir":
            target = _workspace_path(rest.strip())
            target.mkdir(parents=True, exist_ok=True)
            await msg.reply_text("✅ تم إنشاء المجلد داخل مساحة العمل.")
        elif action == "read":
            target = _workspace_path(rest.strip())
            if not target.is_file() or target.stat().st_size > MAX_TEXT:
                raise ValueError("الملف غير موجود أو أكبر من 12KB.")
            await msg.reply_text("<pre>" + _html(target.read_text(encoding="utf-8"))[:3800] + "</pre>", parse_mode="HTML")
        elif action == "write":
            name, sep, body = rest.partition("|")
            if not sep or not name.strip() or len(body) > MAX_TEXT:
                raise ValueError("الاستخدام: /workspace write file.txt | محتوى الملف")
            target = _workspace_path(name.strip())
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(body.lstrip(), encoding="utf-8")
            await msg.reply_text(f"✅ تم حفظ الملف داخل مساحة العمل: {target.name}")
        else:
            raise ValueError("الأوامر: mkdir NAME أو read NAME أو write NAME | TEXT")
    except Exception as exc:
        await msg.reply_text("❌ " + str(exc)[:500])


async def sql_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    query = " ".join(context.args).strip()
    if not msg:
        return
    if not query:
        await msg.reply_text("استخدم /sql SELECT sqlite_version(); — قاعدة مختبر مستقلة، SELECT فقط.")
        return
    if not re.match(r"(?is)^\s*(SELECT|WITH)\b", query) or ";" in query.rstrip().rstrip(";"):
        await msg.reply_text("⛔ المسموح استعلام SELECT أو WITH واحد فقط.")
        return
    try:
        def run_query():
            SQLITE_LAB.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(SQLITE_LAB, timeout=3)
            try:
                conn.execute("PRAGMA query_only=ON")
                conn.set_progress_handler(lambda: 1, 100000)
                cur = conn.execute(query)
                rows = cur.fetchmany(30)
                return [list(row) for row in rows], [x[0] for x in (cur.description or [])]
            finally:
                conn.close()
        rows, columns = await asyncio.to_thread(run_query)
        output = json.dumps({"columns": columns, "rows": rows}, ensure_ascii=False, default=str)
        await msg.reply_text("🗄️ SQL LAB\n<pre>" + _html(output[:3500]) + "</pre>", parse_mode="HTML")
    except Exception as exc:
        await msg.reply_text("❌ SQL error: " + str(exc)[:500])



async def api_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Read-only JSON API tester; GET only, public destinations, no redirects."""
    msg = update.effective_message
    target = " ".join(context.args).strip()
    if not msg:
        return
    if not target:
        await msg.reply_text("الاستخدام: /api https://api.example.com/endpoint")
        return
    try:
        parsed, host, addresses = await asyncio.to_thread(_safe_target, target)
        def fetch_json():
            response = requests.get(
                parsed.geturl(), timeout=(5, 10), allow_redirects=False, stream=True,
                headers={"Accept": "application/json", "User-Agent": "MOSTAFA-AI-API-Inspector/1.0"},
            )
            try:
                chunks = []
                size = 0
                for chunk in response.iter_content(1024):
                    size += len(chunk)
                    if size > 12000:
                        raise ValueError("استجابة API أكبر من 12KB.")
                    chunks.append(chunk)
                raw = b"".join(chunks).decode(response.encoding or "utf-8", errors="replace")
                return response.status_code, response.headers.get("content-type", ""), raw
            finally:
                response.close()
        status, content_type, raw = await asyncio.to_thread(fetch_json)
        if "json" not in content_type.lower():
            await msg.reply_text(f"HTTP {status} — Content-Type: {content_type or 'unknown'}\nالاستجابة ليست JSON.")
            return
        parsed_json = json.loads(raw)
        pretty = json.dumps(parsed_json, ensure_ascii=False, indent=2)
        await msg.reply_text(
            f"🧪 API GET TEST\nHost: {host}\nResolved: {', '.join(addresses)}\n"
            f"HTTP: {status}\n<pre>{_html(pretty[:3000])}</pre>",
            parse_mode="HTML",
        )
    except Exception as exc:
        await msg.reply_text("❌ API test failed: " + str(exc)[:500])


async def sandbox_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    if not msg:
        return
    endpoint = os.getenv("SANDBOX_API_URL", "").strip()
    if endpoint:
        await msg.reply_text(
            "تم ضبط SANDBOX_API_URL، لكن واجهة تنفيذ الأكواد لم تُفعّل تلقائيًا؛ "
            "يلزم إعداد مشغل معزول متوافق ومراجعته قبل إرسال أي كود إليه."
        )
    else:
        await msg.reply_text(
            "🧪 Sandbox runner: غير مُعدّ.\n"
            "تشغيل Python/JavaScript يحتاج خدمة حاويات منفصلة بحدود CPU/RAM/وقت وشبكة وملفات. "
            "لن أشغّل كود المستخدم داخل عملية البوت أو على أسراره."
        )


async def archive_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    if not msg:
        return
    doc = msg.document
    if not doc or not (doc.file_name or "").lower().endswith(".zip"):
        await msg.reply_text("ارفع ملف ZIP ثم اكتب /archive في نفس الرسالة كتعليق، أو أرسل ZIP مع التعليق /archive.")
        return
    if doc.file_size and doc.file_size > 20 * 1024 * 1024:
        await msg.reply_text("حجم ZIP أكبر من 20MB.")
        return
    status = await msg.reply_text("📦 بفحص محتويات ZIP بدون فكها...")
    temp_dir = tempfile.mkdtemp(prefix="mostafa_zip_")
    try:
        tg_file = await context.bot.get_file(doc.file_id)
        path = Path(temp_dir) / "upload.zip"
        await tg_file.download_to_drive(str(path))
        def inspect():
            with zipfile.ZipFile(path) as archive:
                infos = archive.infolist()
                total = sum(x.file_size for x in infos)
                suspicious = [x.filename for x in infos if Path(x.filename).is_absolute() or ".." in Path(x.filename).parts]
                return len(infos), total, suspicious[:10], [x.filename for x in infos[:40]]
        count, total, suspicious, names = await asyncio.to_thread(inspect)
        await status.edit_text(
            f"📦 ZIP REPORT\nFiles: {count}\nUncompressed size: {total:,} bytes\n"
            f"Unsafe paths: {suspicious or 'none detected'}\n\n"
            + "\n".join(names)
        )
    except Exception as exc:
        await status.edit_text("❌ ZIP غير صالح أو تعذر فحصه: " + str(exc)[:300])
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def register_terminal_suite(application: Application):
    handlers = [
        ("terminal", terminal_command), ("dns", dns_command), ("ssl", ssl_command),
        ("http", http_command), ("ipinfo", ipinfo_command), ("qr", qr_command),
        ("json", json_command), ("api", api_command), ("workspace", workspace_command), ("sql", sql_command),
        ("sandbox", sandbox_command), ("archive", archive_command),
    ]
    for command, callback in handlers:
        application.add_handler(CommandHandler(command, callback))
