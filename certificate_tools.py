"""Owner-only Apple certificate preparation for the existing MOSTAFA AI bot.

This tool creates a private key and CSR, then packages an Apple-issued matching
certificate with the owner's provisioning profile. It does not issue certificates.
"""
import io
import logging
import secrets
import zipfile

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from telegram import Update
from telegram.ext import ContextTypes

from admin import is_admin

logger = logging.getLogger("MOSTAFA_AI_CERT")


def _clear_session(data):
    data.pop("cert_private_key", None)
    data.pop("cert_profile", None)
    data.pop("cert_certificate", None)
    data.pop("cert_state", None)


async def cert_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.effective_message
    chat = update.effective_chat
    if not user or not message:
        return
    if not is_admin(user.id):
        await message.reply_text("⛔ الأمر ده متاح للمالك فقط.")
        return
    if not chat or chat.type != "private":
        await message.reply_text("🔒 استخدم الأمر في المحادثة الخاصة مع البوت فقط.")
        return

    _clear_session(context.user_data)
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = x509.Name([
        x509.NameAttribute(x509.NameOID.COMMON_NAME, "MOSTAFA AI Certificate Request")
    ])
    csr = (
        x509.CertificateSigningRequestBuilder()
        .subject_name(subject)
        .sign(private_key, hashes.SHA256())
    )
    private_bytes = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    csr_bytes = csr.public_bytes(serialization.Encoding.PEM)
    context.user_data["cert_private_key"] = private_bytes
    context.user_data["cert_state"] = "awaiting_files"

    output = io.BytesIO(csr_bytes)
    output.name = "MOSTAFA_AI_Certificate_Request.csr"
    await message.reply_document(
        document=output,
        filename=output.name,
        caption=(
            "🧾 ده ملف CSR الخاص بطلب الشهادة. استخدمه داخل حساب Apple Developer "
            "المصرّح لك به لإصدار شهادة رسمية.\n\n"
            "بعد استلام الشهادة من Apple، ابعت ملف .cer هنا، وبعده ملف "
            ".mobileprovision. المفتاح الخاص محفوظ مؤقتًا في ذاكرة البوت فقط."
        ),
    )


async def cert_cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.effective_message
    if not user or not message:
        return
    if not is_admin(user.id):
        await message.reply_text("⛔ الأمر ده متاح للمالك فقط.")
        return
    _clear_session(context.user_data)
    await message.reply_text("تم إلغاء جلسة تجهيز الشهادة ومسح المفتاح المؤقت من ذاكرة البوت.")


def _load_certificate(raw: bytes):
    try:
        return x509.load_der_x509_certificate(raw)
    except ValueError:
        return x509.load_pem_x509_certificate(raw)


async def _finish_if_ready(message, context):
    data = context.user_data
    if not data.get("cert_certificate") or not data.get("cert_profile"):
        missing = []
        if not data.get("cert_certificate"):
            missing.append(".cer")
        if not data.get("cert_profile"):
            missing.append(".mobileprovision")
        await message.reply_text("وصل الملف. لسه مستني: " + " و ".join(missing))
        return

    try:
        private_key = serialization.load_pem_private_key(
            data["cert_private_key"], password=None
        )
        certificate = _load_certificate(data["cert_certificate"])
        private_public = private_key.public_key().public_bytes(
            serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        cert_public = certificate.public_key().public_bytes(
            serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        if private_public != cert_public:
            raise ValueError(
                "الشهادة لا تطابق المفتاح الخاص الذي أنشأه البوت. ابدأ /cert من جديد "
                "واستخدم ملف CSR الصحيح عند إصدار الشهادة."
            )

        password = secrets.token_urlsafe(18)
        p12_bytes = pkcs12.serialize_key_and_certificates(
            name=b"MOSTAFA AI",
            key=private_key,
            cert=certificate,
            cas=None,
            encryption_algorithm=serialization.BestAvailableEncryption(password.encode("utf-8")),
        )
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            bundle.writestr("Certificate.p12", p12_bytes)
            bundle.writestr("Certificate.mobileprovision", data["cert_profile"])
        archive.seek(0)
        archive.name = "MOSTAFA_AI_Certificate_Bundle.zip"
        await message.reply_document(
            document=archive,
            filename=archive.name,
            caption=(
                "✅ تم تجهيز الحزمة. تحتوي على شهادة P12 وملف Mobile Provision. "
                "احتفظ بها لنفسك وفي مكان آمن."
            ),
        )
        await message.reply_text(
            "🔑 كلمة مرور Certificate.p12 (اعرضها واحفظها في مكان آمن):\n"
            + password
            + "\n\nلن تُضاف كلمة المرور إلى ملف ZIP."
        )
    except Exception as exc:
        logger.warning("Certificate bundle creation failed: %s", type(exc).__name__)
        await message.reply_text(f"❌ تعذر تجهيز الحزمة: {exc}")
    finally:
        _clear_session(data)


async def cert_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.effective_message
    chat = update.effective_chat
    if not user or not message or not is_admin(user.id):
        return
    if not chat or chat.type != "private":
        await message.reply_text("🔒 ابعت الملفات في المحادثة الخاصة مع البوت فقط.")
        return
    if context.user_data.get("cert_state") != "awaiting_files":
        return
    document = message.document
    if not document:
        return
    filename = (document.file_name or "").lower()
    if not (filename.endswith(".cer") or filename.endswith(".der")
            or filename.endswith(".pem") or filename.endswith(".mobileprovision")):
        await message.reply_text("ابعت ملف الشهادة .cer أو ملف .mobileprovision فقط.")
        return

    telegram_file = await context.bot.get_file(document.file_id)
    buffer = io.BytesIO()
    await telegram_file.download_to_memory(out=buffer)
    raw = buffer.getvalue()
    if not raw or len(raw) > 10 * 1024 * 1024:
        await message.reply_text("❌ الملف فارغ أو أكبر من الحد المسموح (10 MB).")
        return

    if filename.endswith(".mobileprovision"):
        context.user_data["cert_profile"] = raw
        await message.reply_text("✅ تم استلام ملف Mobile Provision.")
    else:
        try:
            _load_certificate(raw)
        except ValueError:
            await message.reply_text("❌ ملف الشهادة غير صالح. ابعت ملف CER/PEM صادر من Apple.")
            return
        context.user_data["cert_certificate"] = raw
        await message.reply_text("✅ تم استلام شهادة Apple.")
    await _finish_if_ready(message, context)
