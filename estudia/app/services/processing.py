"""Content extraction of an uploaded file (UC-04). Runs in the background."""
import subprocess
from pathlib import Path

from ..db import SessionLocal
from ..models import FileStatus, StoredFile
from . import gemini, storage
from .api_key import get_api_key
from .exam_extraction import extract_exam


def _extract_pdf_locally(path: Path) -> str | None:
    """Extract selectable PDF text without depending on Gemini availability."""
    try:
        result = subprocess.run(
            ["pdftotext", "-layout", str(path), "-"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    text = result.stdout.strip()
    return text if len(text) >= 80 else None


def process_file(file_id: int) -> None:
    with SessionLocal() as db:
        f = db.get(StoredFile, file_id)
        if f is None:
            return
        path = storage.path_of(f.stored_name)
        try:
            if f.mime_type == "text/markdown":
                text = path.read_text(encoding="utf-8")
            elif f.mime_type == "application/pdf":
                text = _extract_pdf_locally(path)
                if text is None:
                    key = get_api_key(db)
                    if not key:
                        raise gemini.GeminiError(
                            "No Gemini API key configured. Add it and retry.", retryable=True
                        )
                    text = gemini.extract_text(key, path.read_bytes(), f.mime_type)
            else:
                key = get_api_key(db)
                if not key:
                    raise gemini.GeminiError(
                        "No Gemini API key configured. Add it and retry.", retryable=True
                    )
                text = gemini.extract_text(key, path.read_bytes(), f.mime_type)
            if not text.strip():
                raise gemini.GeminiError("No text could be extracted.", retryable=False)
            f.extracted_text = text
            f.status = FileStatus.processed.value
            f.error = None
            db.commit()

            if f.kind == "exam":
                try:
                    extract_exam(db, f)
                except gemini.GeminiError:
                    # The source file is processed; exam extraction can be retried separately.
                    pass
        except gemini.GeminiError as e:
            # retryable errors (no key, quota, network) stay "pending"
            f.status = (FileStatus.pending if e.retryable else FileStatus.failed).value
            f.error = str(e)
        except OSError:
            f.status = FileStatus.failed.value
            f.error = "The stored file could not be read."
        db.commit()
