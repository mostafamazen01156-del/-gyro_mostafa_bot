"""Minimal one-shot client for a standard SMM panel API.

Credentials are read only from environment variables. Never place panel keys in source.
"""
import math
import os
from urllib.parse import urlparse

import requests


class SMMError(Exception):
    pass


def _settings():
    api_url = os.getenv("SMM_API_URL", "https://smmxpepo.shop/api/v2").strip()
    api_key = os.getenv("SMM_API_KEY", "").strip()
    service_id = os.getenv("SMM_SERVICE_ID", "1548").strip()
    try:
        max_quantity = int(os.getenv("SMM_MAX_QUANTITY", "5000"))
    except ValueError as exc:
        raise SMMError("SMM_MAX_QUANTITY لازم يكون رقم صحيح.") from exc
    if not api_key:
        raise SMMError("اضبط SMM_API_KEY كمتغير سري في الاستضافة.")
    parsed = urlparse(api_url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise SMMError("SMM_API_URL لازم يكون رابط HTTPS صحيح.")
    if not service_id.isdigit() or max_quantity < 1:
        raise SMMError("إعدادات الخدمة أو الحد الأقصى غير صحيحة.")
    return api_url, api_key, int(service_id), max_quantity


def _post(data):
    api_url, api_key, _, _ = _settings()
    payload = {"key": api_key, **data}
    try:
        response = requests.post(api_url, data=payload, timeout=(8, 20))
        response.raise_for_status()
        result = response.json()
    except requests.RequestException as exc:
        raise SMMError("تعذر الاتصال بلوحة المزود.") from exc
    except ValueError as exc:
        raise SMMError("رد لوحة المزود ليس JSON صالحًا.") from exc
    if isinstance(result, dict) and result.get("error"):
        raise SMMError(str(result["error"])[:400])
    return result


def _validate_link(link):
    parsed = urlparse((link or "").strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise SMMError("الرابط لازم يبدأ بـ https:// أو http://.")
    if parsed.username or parsed.password:
        raise SMMError("الروابط التي تحتوي بيانات تسجيل دخول غير مقبولة.")
    return link.strip()


def quote_order(link, quantity):
    link = _validate_link(link)
    api_url, api_key, service_id, max_quantity = _settings()
    if quantity < 1 or quantity > max_quantity:
        raise SMMError(f"الكمية المسموحة من 1 إلى {max_quantity}.")
    services = _post({"action": "services"})
    if not isinstance(services, list):
        raise SMMError("صيغة قائمة الخدمات غير متوقعة.")
    service = next((item for item in services
                    if isinstance(item, dict) and str(item.get("service")) == str(service_id)), None)
    if not service:
        raise SMMError(f"الخدمة {service_id} غير موجودة في لوحة المزود.")
    try:
        rate = float(service["rate"])
        minimum = int(service.get("min", 1))
        maximum = int(service.get("max", max_quantity))
    except (KeyError, TypeError, ValueError) as exc:
        raise SMMError("بيانات السعر أو حدود الخدمة غير صالحة.") from exc
    if not math.isfinite(rate) or rate < 0 or minimum < 1 or maximum < minimum:
        raise SMMError("بيانات الخدمة غير منطقية.")
    if quantity < minimum or quantity > min(maximum, max_quantity):
        raise SMMError(f"حدود الخدمة: من {minimum} إلى {min(maximum, max_quantity)}.")
    return {
        "service_id": service_id,
        "name": str(service.get("name", "خدمة بدون اسم"))[:120],
        "rate": rate,
        "estimated_cost": rate * quantity / 1000.0,
        "minimum": minimum,
        "maximum": min(maximum, max_quantity),
    }


def submit_order(link, quantity, service_id):
    link = _validate_link(link)
    _, _, configured_service_id, max_quantity = _settings()
    if str(service_id) != str(configured_service_id):
        raise SMMError("معرّف الخدمة لا يطابق الإعداد الحالي.")
    if quantity < 1 or quantity > max_quantity:
        raise SMMError(f"الكمية المسموحة من 1 إلى {max_quantity}.")
    result = _post({
        "action": "add",
        "service": configured_service_id,
        "link": link,
        "quantity": quantity,
    })
    if not isinstance(result, dict) or result.get("order") is None:
        raise SMMError("المزود لم يرجع رقم طلب واضح؛ راجع لوحة المزود قبل إعادة المحاولة.")
    return {"order_id": str(result["order"])[:100]}
