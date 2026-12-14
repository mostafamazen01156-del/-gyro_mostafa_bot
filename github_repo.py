"""Download a public GitHub repository as one complete ZIP archive."""
import os
import re
import shutil
import tempfile
import zipfile
from urllib.parse import quote, urlparse



TELEGRAM_SAFE_PART_BYTES = 45 * 1024 * 1024
API_HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "MOSTAFA-AI-Telegram-Bot/1.0",
    "X-GitHub-Api-Version": "2022-11-28",
}


class GitHubDownloadError(Exception):
    pass


def _repository_parts(url):
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or (parsed.hostname or "").lower() not in {
        "github.com", "www.github.com"
    }:
        raise GitHubDownloadError("ابعت رابط مستودع GitHub صحيح.")
    parts = [part for part in parsed.path.strip("/").split("/") if part]
    if len(parts) < 2:
        raise GitHubDownloadError("الرابط لازم يكون بالشكل github.com/owner/repository.")
    owner, repo = parts[0], parts[1]
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", owner) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", repo):
        raise GitHubDownloadError("اسم المستودع في الرابط غير صالح.")
    repo = repo.removesuffix(".git")
    branch = None
    if len(parts) >= 4 and parts[2] == "tree":
        branch = parts[3]
    return owner, repo, branch


def download_github_repository(url):
    import requests

    owner, repo, requested_branch = _repository_parts(url)
    api_url = f"https://api.github.com/repos/{owner}/{repo}"
    try:
        response = requests.get(api_url, headers=API_HEADERS, timeout=(10, 25))
    except requests.RequestException as exc:
        raise GitHubDownloadError("تعذر الاتصال بـ GitHub. جرّب مرة تانية.") from exc

    if response.status_code == 404:
        raise GitHubDownloadError("المستودع غير موجود أو خاص. أقدر أنزّل المستودعات العامة فقط.")
    if response.status_code == 403:
        raise GitHubDownloadError("GitHub رفض الطلب مؤقتًا بسبب حدود الاستخدام. جرّب بعد شوية.")
    if not response.ok:
        raise GitHubDownloadError(f"GitHub رجّع خطأ HTTP {response.status_code}.")
    metadata = response.json()
    branch = requested_branch or metadata.get("default_branch")
    if not branch:
        raise GitHubDownloadError("مش قادر أحدد الفرع الأساسي للمستودع.")

    archive_url = f"https://api.github.com/repos/{owner}/{repo}/zipball/{quote(branch, safe='')}"
    temp_dir = tempfile.mkdtemp(prefix="mostafa_github_")
    archive_path = os.path.join(temp_dir, f"{repo[:80]}.zip")
    total = 0
    try:
        with requests.get(
            archive_url, headers=API_HEADERS, stream=True,
            timeout=(15, 60), allow_redirects=True
        ) as download:
            if download.status_code == 404:
                raise GitHubDownloadError("الفرع المطلوب مش موجود في المستودع.")
            if not download.ok:
                raise GitHubDownloadError(f"فشل تنزيل المستودع (HTTP {download.status_code}).")
            with open(archive_path, "wb") as output:
                for chunk in download.iter_content(1024 * 512):
                    if not chunk:
                        continue
                    total += len(chunk)
                    output.write(chunk)

        with zipfile.ZipFile(archive_path, "r") as archive:
            file_count = sum(1 for item in archive.infolist() if not item.is_dir())
            if file_count == 0:
                raise GitHubDownloadError("المستودع لا يحتوي على ملفات قابلة للتنزيل.")
        return temp_dir, archive_path, f"{owner}/{repo}", branch, file_count, total
    except Exception:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise



def split_archive_for_telegram(archive_path, output_dir):
    """Split a large ZIP into Telegram-safe binary parts without a total-size cap."""
    part_paths = []
    part_number = 1
    with open(archive_path, "rb") as source:
        while True:
            chunk = source.read(TELEGRAM_SAFE_PART_BYTES)
            if not chunk:
                break
            part_path = os.path.join(output_dir, f"{os.path.basename(archive_path)}.part{part_number:03d}")
            with open(part_path, "wb") as part:
                part.write(chunk)
            part_paths.append(part_path)
            part_number += 1
    return part_paths
