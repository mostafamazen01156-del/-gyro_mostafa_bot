import ipaddress
import os
import socket
from urllib.parse import urljoin, urlparse, unquote

import requests
from bs4 import BeautifulSoup

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}
FILE_EXTS = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".zip", ".rar", ".7z", ".txt", ".csv"}
MAX_FILES = 10
MAX_BYTES = 8 * 1024 * 1024


def _public_url(url):
    try:
        p = urlparse(url)
        if p.scheme not in ("http", "https") or not p.hostname:
            return False
        host = p.hostname.lower().rstrip(".")
        if host == "localhost" or host.endswith((".localhost", ".local")):
            return False
        infos = socket.getaddrinfo(host, p.port or (443 if p.scheme == "https" else 80), type=socket.SOCK_STREAM)
        return bool(infos) and all(ipaddress.ip_address(x[4][0].split("%")[0]).is_global for x in infos)
    except Exception:
        return False


def _download(url):
    current = url
    headers = {"User-Agent": "Mozilla/5.0 (compatible; MOSTAFA-AI/1.0)"}
    for _ in range(6):
        if not _public_url(current):
            raise ValueError("رابط غير عام أو غير آمن")
        with requests.get(current, headers=headers, stream=True, timeout=(8, 20), allow_redirects=False) as response:
            if response.is_redirect:
                location = response.headers.get("Location")
                if not location:
                    raise ValueError("تحويل غير صالح")
                current = urljoin(current, location)
                continue
            response.raise_for_status()
            if int(response.headers.get("Content-Length", "0") or 0) > MAX_BYTES:
                raise ValueError("الملف أكبر من 8 ميجابايت")
            chunks, total = [], 0
            for chunk in response.iter_content(65536):
                if chunk:
                    total += len(chunk)
                    if total > MAX_BYTES:
                        raise ValueError("الملف أكبر من 8 ميجابايت")
                    chunks.append(chunk)
            name = unquote(os.path.basename(urlparse(current).path)) or "download"
            return name[:120], b"".join(chunks), response.headers.get("Content-Type", "")
    raise ValueError("تحويلات كثيرة")


def extract_and_download(html, base_url):
    soup = BeautifulSoup(html, "html.parser")
    candidates = {}
    for tag in soup.find_all(["img", "a", "source"]):
        is_image = tag.name in ("img", "source")
        attrs = ("src", "data-src", "data-original", "srcset") if is_image else ("href",)
        for attr in attrs:
            value = tag.get(attr)
            if not value:
                continue
            values = [part.strip().split()[0] for part in value.split(",") if part.strip()] if attr == "srcset" else [value]
            for raw in values:
                url = urljoin(base_url, raw)
                ext = os.path.splitext(urlparse(url).path.lower())[1]
                if is_image and (ext in IMAGE_EXTS or tag.name == "img"):
                    kind = "image"
                elif not is_image and (ext in FILE_EXTS or tag.has_attr("download")):
                    kind = "file"
                else:
                    continue
                if _public_url(url):
                    candidates[url] = kind
    results, errors = [], []
    for url, kind in list(candidates.items())[:MAX_FILES]:
        try:
            name, data, content_type = _download(url)
            if kind == "image" and not content_type.startswith("image/") and os.path.splitext(name)[1].lower() not in IMAGE_EXTS:
                continue
            results.append((name, data, kind))
        except Exception as exc:
            errors.append(str(exc)[:100])
    return len(candidates), results, errors
