"""Validation and disk storage of uploaded files (NFR-03, NFR-04)."""
import hashlib
import uuid
from pathlib import Path

from ..config import settings

ALLOWED = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".md": "text/markdown",
}


class InvalidFile(ValueError):
    pass


def detect_mime(filename: str, content: bytes) -> str:
    """Check the extension AND the real content, not only the name."""
    ext = Path(filename).suffix.lower()
    mime = ALLOWED.get(ext)
    if mime is None:
        raise InvalidFile("Unsupported format. Allowed: PDF, JPG/JPEG, PNG, MD.")
    if not content:
        raise InvalidFile("The file is empty.")
    if len(content) > settings.max_upload_bytes:
        raise InvalidFile(f"The file is larger than {settings.max_upload_mb} MB.")
    if mime == "application/pdf" and not content.startswith(b"%PDF"):
        raise InvalidFile("The file is not a real PDF.")
    if mime == "image/jpeg" and not content.startswith(b"\xff\xd8\xff"):
        raise InvalidFile("The file is not a real JPG/JPEG.")
    if mime == "image/png" and not content.startswith(b"\x89PNG\r\n\x1a\n"):
        raise InvalidFile("The file is not a real PNG.")
    if mime == "text/markdown":
        try:
            content.decode("utf-8")
        except UnicodeDecodeError:
            raise InvalidFile("The Markdown file must be UTF-8 text.")
    return mime


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def save(content: bytes, filename: str) -> str:
    """Save with a generated name; the original name is never used as a path."""
    stored_name = f"{uuid.uuid4().hex}{Path(filename).suffix.lower()}"
    (settings.upload_dir / stored_name).write_bytes(content)
    return stored_name


def path_of(stored_name: str) -> Path:
    return settings.upload_dir / stored_name


def delete(stored_name: str) -> None:
    path_of(stored_name).unlink(missing_ok=True)
