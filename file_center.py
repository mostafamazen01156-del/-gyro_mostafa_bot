"""Safe document inspection helpers for Telegram uploads."""
import csv, io, json, os, zipfile
from pathlib import Path

MAX_INPUT_BYTES = 20 * 1024 * 1024
TEXT_EXTS = {".txt", ".md", ".py", ".js", ".ts", ".jsx", ".tsx", ".json", ".yaml", ".yml", ".toml", ".ini", ".log", ".html", ".css", ".sql", ".sh", ".xml", ".csv"}

def inspect_file(path):
    p = Path(path)
    if not p.is_file():
        raise ValueError("الملف غير موجود.")
    if p.stat().st_size > MAX_INPUT_BYTES:
        raise ValueError("حجم الملف أكبر من 20 ميجابايت.")
    ext = p.suffix.lower()
    if ext in TEXT_EXTS:
        raw = p.read_bytes()
        text = raw.decode("utf-8-sig", errors="replace")
        if ext == ".json":
            try: text = json.dumps(json.loads(text), ensure_ascii=False, indent=2)
            except Exception: pass
        return {"kind":"text", "name":p.name, "text":text[:50000]}
    if ext == ".pdf":
        try:
            from pypdf import PdfReader
            reader = PdfReader(str(p))
            return {"kind":"pdf", "name":p.name, "pages":len(reader.pages),
                    "text":"\n".join((page.extract_text() or "") for page in reader.pages)[:50000]}
        except ImportError:
            raise ValueError("قارئ PDF غير مثبت حاليًا.")
    if ext == ".docx":
        try:
            from docx import Document
            doc = Document(str(p))
            paras = [x.text for x in doc.paragraphs if x.text.strip()]
            for table in doc.tables:
                paras.extend(" | ".join(c.text for c in row.cells) for row in table.rows)
            return {"kind":"docx", "name":p.name, "text":"\n".join(paras)[:50000]}
        except ImportError:
            raise ValueError("قارئ Word غير مثبت حاليًا.")
    if ext == ".xlsx":
        try:
            from openpyxl import load_workbook
            wb = load_workbook(str(p), read_only=True, data_only=True)
            chunks=[]
            for ws in wb.worksheets:
                chunks.append(f"## {ws.title}")
                for row in ws.iter_rows(values_only=True):
                    vals=[str(v) if v is not None else "" for v in row]
                    if any(vals): chunks.append(" | ".join(vals))
                    if len(chunks)>3000: break
            wb.close()
            return {"kind":"xlsx", "name":p.name, "text":"\n".join(chunks)[:50000]}
        except ImportError:
            raise ValueError("قارئ Excel غير مثبت حاليًا.")
    if zipfile.is_zipfile(p):
        with zipfile.ZipFile(p) as z:
            entries=[x for x in z.infolist() if not x.is_dir()]
            return {"kind":"archive", "name":p.name, "text":"\n".join(f"{x.filename} ({x.file_size} bytes)" for x in entries[:1000])}
    raise ValueError("نوع الملف غير مدعوم للتحليل حتى الآن.")
