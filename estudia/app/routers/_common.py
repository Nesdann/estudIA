from contextlib import contextmanager
from datetime import datetime, timezone
import math

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..models import Subject
from ..services.ai_tasks import TaskError
from ..services.gemini import GeminiError, GeminiLimitError


def subject_or_404(db: Session, subject_id: int) -> Subject:
    subject = db.get(Subject, subject_id)
    if subject is None:
        raise HTTPException(404, "Subject not found.")
    return subject


@contextmanager
def ai_errors():
    """Translate AI errors into clear HTTP errors (FR-22)."""
    try:
        yield
    except TaskError as e:
        raise HTTPException(e.status_code, str(e))
    except GeminiLimitError as e:
        retry_after = max(1, math.ceil((e.retry_at - datetime.now(timezone.utc)).total_seconds()))
        raise HTTPException(429, str(e), headers={"Retry-After": str(retry_after)})
    except GeminiError as e:
        # 503 = try again later, 502 = Gemini refused the request
        raise HTTPException(503 if e.retryable else 502, str(e))
