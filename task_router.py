"""Intent routing helpers: keep normal chat separate from browser tasks."""
import re
from urllib.parse import urlparse


_URL_RE = re.compile(r"https?://[^\s<>\]\)]+", re.I)

_BROWSER_ACTION_RE = re.compile(
    r"(?:افتح|ادخل|خش(?:\s+على)?|تصفح|روح(?:\s+على)?|استخرج|نزّل|نزل|حمّل|حمل|"
    r"هات(?:لي)?|ابعت(?:لي)?|اجمع|اعرض|اضغط|املأ|املئ|"
    r"open|visit|browse|navigate|extract|download|scrape|click|fetch|get\s+the|"
    r"send\s+me|show\s+me)",
    re.I,
)
_SITE_REFERENCE_RE = re.compile(
    r"(?:الموقع|الصفحة|الرابط|جواه|جواها|منه|منها|المستودع|الريبو|"
    r"github|جيت.?هاب|repository|repo|the\s+site|the\s+page|the\s+repo)",
    re.I,
)
_GITHUB_CONTENT_RE = re.compile(
    r"(?:كود|اكواد|أكواد|الكود|الأكواد|ملفات|المستودع|الريبو|"
    r"source\s*code|all\s+files|repository|repo)",
    re.I,
)


def extract_url(text):
    match = _URL_RE.search(text or "")
    return match.group(0).rstrip(".,!?؛،") if match else None


def is_github_repository_request(text):
    url = extract_url(text)
    if not url:
        return False
    try:
        parsed = urlparse(url)
        if (parsed.hostname or "").lower() not in {"github.com", "www.github.com"}:
            return False
    except ValueError:
        return False
    intent_text = _URL_RE.sub(" ", text)
    return bool(_GITHUB_CONTENT_RE.search(intent_text) and _BROWSER_ACTION_RE.search(intent_text))


def should_open_browser(text, has_session=False):
    """Only explicit website actions enter browser mode; old sessions never hijack chat."""
    if not text:
        return False
    intent_text = _URL_RE.sub(" ", text)
    if extract_url(text):
        return bool(_BROWSER_ACTION_RE.search(intent_text))
    return bool(
        has_session
        and _SITE_REFERENCE_RE.search(intent_text)
        and _BROWSER_ACTION_RE.search(intent_text)
    )


def is_image_followup(text):
    """Only attach recent image context when the wording points back to that image."""
    return bool(re.search(
        r"(?:الصورة|الصوره|فيها|اعملها|خليها|عدلها|عدّلها|"
        r"احذفها|امسحها|شيلها|غيرها|غيّرها|قصها|كبرها|كبّرها|صغرها|صغّرها|"
        r"ترجمها|اقرأها|اقراها|حللها|اشرحها|"
        r"this image|the image|in the picture|edit the image|remove .* image|crop .* image|translate .* image)",
        text or "", re.I
    ))
