from __future__ import annotations
import csv, io, re
from pathlib import Path
from docx import Document

ALLOWED = {".pdf", ".docx", ".txt", ".csv", ".png", ".jpg", ".jpeg", ".webp", ".wav", ".mp3", ".m4a", ".ogg", ".webm"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".ogg", ".webm"}

def extract_text(path: str, filename: str) -> str:
    p=Path(path); suffix=p.suffix.lower()
    if suffix == ".txt": return p.read_text(encoding="utf-8", errors="ignore")
    if suffix == ".csv":
        try:
            with p.open("r", encoding="utf-8-sig", newline="") as f:
                return "\n".join(" | ".join(row) for row in csv.reader(f))
        except Exception: return ""
    if suffix == ".docx":
        doc=Document(path)
        chunks=[para.text for para in doc.paragraphs if para.text.strip()]
        for table in doc.tables:
            for row in table.rows: chunks.append(" | ".join(cell.text for cell in row.cells))
        return "\n".join(chunks)
    if suffix == ".pdf":
        try:
            import fitz
            doc=fitz.open(path)
            return "\n".join(page.get_text("text") for page in doc)
        except Exception as exc:
            return f"[PDF text extraction failed: {exc}]"
    if suffix in AUDIO_EXTS:
        try:
            from faster_whisper import WhisperModel
            model=_whisper_model()
            segments, _info=model.transcribe(path, beam_size=1, vad_filter=True)
            return " ".join(segment.text.strip() for segment in segments).strip()
        except ImportError:
            return ""
        except Exception as exc:
            return f"[Audio transcription failed: {exc}]"
    if suffix in IMAGE_EXTS:
        # OCR is optional and local. Vision model can inspect the original image separately.
        try:
            import pytesseract
            from PIL import Image
            return pytesseract.image_to_string(Image.open(path))
        except Exception:
            return ""
    return ""

_WHISPER=None
def _whisper_model():
    global _WHISPER
    if _WHISPER is None:
        from faster_whisper import WhisperModel
        _WHISPER=WhisperModel("tiny", device="cpu", compute_type="int8")
    return _WHISPER

def chunk_text(text: str, size: int=900, overlap: int=120) -> list[str]:
    text=re.sub(r"\s+", " ", text).strip()
    if not text: return []
    out=[]; start=0
    while start < len(text):
        end=min(len(text), start+size)
        if end < len(text):
            cut=text.rfind(". ", start, end)
            if cut > start+size//2: end=cut+1
        out.append(text[start:end].strip())
        if end == len(text): break
        start=max(end-overlap, start+1)
    return [x for x in out if x]
