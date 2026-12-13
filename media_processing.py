"""Bounded extraction for Telegram images, documents, and optional audio transcription."""
import io
import os
from pathlib import Path

MAX_EXTRACTED_CHARS = 8500
SUPPORTED_TEXT = {".txt", ".md", ".py", ".js", ".ts", ".html", ".css", ".json", ".csv", ".xml", ".yaml", ".yml", ".log"}


def extract_document_text(filename: str, data: bytes) -> str:
    if not data or len(data) > 12 * 1024 * 1024:
        raise ValueError("حجم الملف فارغ أو أكبر من 12 ميجابايت.")
    suffix = Path(filename or "").suffix.lower()
    if suffix in SUPPORTED_TEXT:
        text = data.decode("utf-8-sig", errors="replace")
    elif suffix == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        text = "\n\n".join(page.extract_text() or "" for page in reader.pages[:60])
    elif suffix == ".docx":
        from docx import Document
        document = Document(io.BytesIO(data))
        text = "\n".join(p.text for p in document.paragraphs)
        for table in document.tables[:20]:
            for row in table.rows[:100]:
                text += "\n" + " | ".join(cell.text for cell in row.cells)
    elif suffix in {".xlsx", ".xlsm"}:
        from openpyxl import load_workbook
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        parts = []
        try:
            for sheet in workbook.worksheets[:12]:
                parts.append(f"[Sheet: {sheet.title}]")
                for row in sheet.iter_rows(min_row=1, max_row=500, values_only=True):
                    values = [str(value)[:500] if value is not None else "" for value in row[:30]]
                    if any(values):
                        parts.append(" | ".join(values))
        finally:
            workbook.close()
        text = "\n".join(parts)
    else:
        raise ValueError("نوع الملف غير مدعوم. المدعوم: TXT/MD/كود/JSON/CSV/PDF/DOCX/XLSX.")
    text = text.strip()
    if not text:
        raise ValueError("لم أتمكن من استخراج نص قابل للقراءة من الملف.")
    return text[:MAX_EXTRACTED_CHARS]


async def transcribe_audio(data: bytes, filename: str) -> str:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("تحويل الصوت غير مفعّل: يلزم ضبط OPENAI_API_KEY في الاستضافة.")
    from openai import AsyncOpenAI
    client = AsyncOpenAI(api_key=api_key, timeout=45, max_retries=1)
    audio_file = io.BytesIO(data)
    audio_file.name = os.path.basename(filename or "voice.ogg")
    response = await client.audio.transcriptions.create(
        model=os.getenv("TRANSCRIPTION_MODEL", "gpt-4o-mini-transcribe"),
        file=audio_file,
    )
    return (getattr(response, "text", "") or "").strip()
