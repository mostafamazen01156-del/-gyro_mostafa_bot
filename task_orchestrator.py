"""Intent dispatcher for explicit research, health and code-inspection tasks."""
import re

_SEARCH = re.compile(r"(?:ابحث\s+عن|دورلي\s+على|دور\s+على|هات\s+مصادر|اعمل\s+بحث|search\s+for|research\s+)", re.I)
_HEALTH = re.compile(r"^(?:/health|/monitor|/healthcheck)\b", re.I)
_PYCHECK = re.compile(r"^(?:/pycheck|/checkpython|افحص\\s+كود\\s+python|راجع\\s+تركيب\\s+python)\b", re.I)

def detect_task(text):
    text=(text or "").strip()
    if _HEALTH.search(text): return {"kind":"health","query":""}
    if _PYCHECK.search(text): return {"kind":"pycheck","query":text.split(maxsplit=1)[1] if len(text.split(maxsplit=1))>1 else ""}
    if _SEARCH.search(text): return {"kind":"search","query":_SEARCH.sub("",text,count=1).strip()}
    return None
