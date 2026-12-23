"""API key storage. The key is never returned in full or logged (NFR-01)."""
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Setting

KEY = "gemini_api_key"


def get_api_key(db: Session) -> str | None:
    if settings.env_api_key:  # the environment variable has priority
        return settings.env_api_key
    row = db.get(Setting, KEY)
    return row.value if row else None


def source(db: Session) -> str | None:
    if settings.env_api_key:
        return "env"
    return "database" if db.get(Setting, KEY) else None


def save_api_key(db: Session, api_key: str) -> None:
    row = db.get(Setting, KEY)
    if row:
        row.value = api_key
    else:
        db.add(Setting(key=KEY, value=api_key))
    db.commit()


def delete_api_key(db: Session) -> None:
    row = db.get(Setting, KEY)
    if row:
        db.delete(row)
        db.commit()


def mask(api_key: str) -> str:
    return f"{api_key[:4]}…{api_key[-4:]}" if len(api_key) > 8 else "****"
