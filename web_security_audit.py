"""Passive security posture check for a public website the user owns or may assess."""
import ipaddress
import socket
import ssl
from urllib.parse import urljoin, urlparse

import requests

SECURITY_HEADERS = {
    "strict-transport-security": "HSTS",
    "content-security-policy": "Content-Security-Policy",
    "x-content-type-options": "X-Content-Type-Options",
    "referrer-policy": "Referrer-Policy",
    "permissions-policy": "Permissions-Policy",
    "x-frame-options": "X-Frame-Options (or CSP frame-ancestors)",
}


def _validate_public_url(url):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("استخدم رابط HTTP أو HTTPS صحيح.")
    if parsed.username or parsed.password:
        raise ValueError("الروابط التي تحتوي بيانات دخول مرفوضة.")
    host = parsed.hostname.rstrip(".").lower()
    if host == "localhost" or host.endswith((".localhost", ".local")):
        raise ValueError("العناوين المحلية غير مسموح بفحصها.")
    try:
        addresses = socket.getaddrinfo(
            host, parsed.port or (443 if parsed.scheme == "https" else 80),
            type=socket.SOCK_STREAM,
        )
    except OSError as exc:
        raise ValueError("تعذر حل اسم النطاق.") from exc
    if not addresses:
        raise ValueError("اسم النطاق لا يشير إلى عنوان عام.")
    for item in addresses:
        address = ipaddress.ip_address(item[4][0].split("%")[0])
        if not address.is_global:
            raise ValueError("فحص الشبكات الداخلية أو العناوين الخاصة غير مسموح.")
    return parsed


def audit_public_website(url):
    """Inspect response headers and HTTPS behavior only; sends no exploit payloads."""
    current = url.strip()
    redirects = []
    session = requests.Session()
    session.trust_env = False
    headers = {"User-Agent": "MOSTAFA-AI-Security-Check/1.0"}
    try:
        for _ in range(6):
            parsed = _validate_public_url(current)
            response = session.get(
                current, headers=headers, timeout=(8, 12),
                allow_redirects=False, stream=True, verify=True,
            )
            if response.is_redirect or response.is_permanent_redirect:
                location = response.headers.get("Location")
                response.close()
                if not location:
                    raise ValueError("الموقع أعاد تحويلًا بدون وجهة.")
                target = urljoin(current, location)
                _validate_public_url(target)
                redirects.append((current, target))
                current = target
                continue
            break
        else:
            raise ValueError("عدد التحويلات أكبر من الحد المسموح.")

        try:
            response_headers = {k.lower(): v for k, v in response.headers.items()}
            status = response.status_code
            final_url = current
            server = response.headers.get("Server")
            powered = response.headers.get("X-Powered-By")
            cookies = response.headers.get("Set-Cookie", "")
            tls_ok = parsed.scheme == "https"
            findings = []

            if not tls_ok:
                findings.append(("HIGH", "الموقع النهائي يعمل عبر HTTP وليس HTTPS."))
            for header, label in SECURITY_HEADERS.items():
                if header not in response_headers:
                    if header == "x-frame-options" and "frame-ancestors" in response_headers.get("content-security-policy", "").lower():
                        continue
                    if header == "strict-transport-security" and not tls_ok:
                        continue
                    findings.append(("INFO", f"ترويسة {label} غير موجودة؛ راجع ملاءمتها للموقع."))
            if server:
                findings.append(("INFO", "ترويسة Server تكشف معلومات عن الخادم؛ راجع الحاجة لإظهارها."))
            if powered:
                findings.append(("INFO", "ترويسة X-Powered-By تكشف تقنية التشغيل؛ يُفضّل تقليل التفاصيل."))
            if cookies:
                low = cookies.lower()
                if "secure" not in low:
                    findings.append(("MEDIUM", "يوجد Set-Cookie بدون Secure ظاهر في الترويسة الأولى."))
                if "httponly" not in low:
                    findings.append(("INFO", "يوجد Set-Cookie بدون HttpOnly ظاهر في الترويسة الأولى."))
                if "samesite" not in low:
                    findings.append(("INFO", "يوجد Set-Cookie بدون SameSite ظاهر في الترويسة الأولى."))

            report = [
                "🛡️ فحص أمني أساسي (Passive)",
                f"الرابط النهائي: {final_url}",
                f"HTTP status: {status}",
                f"HTTPS: {'نعم' if tls_ok else 'لا'}",
                f"عدد التحويلات: {len(redirects)}",
                "",
                "النتائج:",
            ]
            if findings:
                report.extend(f"• {level}: {detail}" for level, detail in findings[:20])
            else:
                report.append("لم تظهر مؤشرات من الفحوصات المحدودة.")
            report += [
                "",
                "مهم: ده فحص إعدادات سطحي فقط، مش اختبار اختراق ولا إثبات لخلو الموقع من الثغرات.",
            ]
            return "\n".join(report)[:3800]
        finally:
            response.close()
    finally:
        session.close()
