"""Everything that talks to Gemini lives here (NFR-11)."""
import json
import logging
import random
import re
import time
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from threading import Lock
from typing import Callable, TypeVar

from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from ..config import settings
from ..db import engine
from ..models import GeminiRequestAttempt, Setting

RETRYABLE_CODES = {429, 500, 502, 503, 504}
TIMEOUT_MS = 120_000
MAX_REQUESTS_PER_MINUTE = 4
MAX_REQUESTS_PER_UTC_DAY = 19
MIN_SECONDS_BETWEEN_REQUESTS = 15.1
ROLLING_MINUTE_US = 60_000_000
DAY_US = 86_400_000_000

EXTRACT_PROMPT = (
    "Transcribe ALL the text of this document faithfully. "
    "Keep the structure (titles, lists, tables) using Markdown. "
    "Do not summarize, do not add comments, do not translate. "
    "If there is no readable text, answer with an empty response."
)

T = TypeVar("T", bound=BaseModel)
R = TypeVar("R")

log = logging.getLogger("estudia.gemini")
MODEL_SETTING = "gemini_model"
FALLBACK_MODEL_SETTING = "gemini_fallback_model"


class _RequestRateLimiter:
    """Persist and serialize outbound attempts, including retries, across restarts."""

    def __init__(self, db_engine: Engine | None = None, clock: Callable[[], float] | None = None) -> None:
        self._lock = Lock()
        self._engine = db_engine or engine
        self._clock = clock or (lambda: time.time())

    def _now_us(self) -> int:
        return int(self._clock() * 1_000_000)

    @staticmethod
    def _day_bounds(now_us: int) -> tuple[int, int]:
        now = datetime.fromtimestamp(now_us / 1_000_000, timezone.utc)
        midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
        start = int(midnight.timestamp() * 1_000_000)
        return start, start + DAY_US

    def usage(self) -> dict[str, int | str]:
        now_us = self._now_us()
        day_start_us, next_midnight_us = self._day_bounds(now_us)
        with self._engine.connect() as conn:
            minute_count = conn.execute(
                select(func.count()).select_from(GeminiRequestAttempt).where(
                    GeminiRequestAttempt.requested_at_us > now_us - ROLLING_MINUTE_US
                )
            ).scalar_one()
            day_count = conn.execute(
                select(func.count()).select_from(GeminiRequestAttempt).where(
                    GeminiRequestAttempt.requested_at_us >= day_start_us
                )
            ).scalar_one()
            last_us = conn.execute(
                select(func.max(GeminiRequestAttempt.requested_at_us))
            ).scalar_one()

        next_allowed_us = now_us
        if last_us is not None:
            next_allowed_us = max(next_allowed_us, last_us + int(MIN_SECONDS_BETWEEN_REQUESTS * 1_000_000))
        if day_count >= MAX_REQUESTS_PER_UTC_DAY:
            next_allowed_us = max(next_allowed_us, next_midnight_us)

        return {
            "minute_requests": minute_count,
            "minute_limit": MAX_REQUESTS_PER_MINUTE,
            "daily_requests": day_count,
            "daily_limit": MAX_REQUESTS_PER_UTC_DAY,
            "next_request_at": datetime.fromtimestamp(next_allowed_us / 1_000_000, timezone.utc).isoformat(),
            "daily_reset_at": datetime.fromtimestamp(next_midnight_us / 1_000_000, timezone.utc).isoformat(),
        }

    def wait_for_slot(self) -> None:
        # BEGIN IMMEDIATE serializes check-and-reserve even if multiple app processes
        # point at the same SQLite database. Never hold a DB transaction while waiting.
        with self._lock:
            while True:
                now_us = self._now_us()
                day_start_us, next_midnight_us = self._day_bounds(now_us)
                delay = 0.0
                with self._engine.connect() as conn:
                    conn.exec_driver_sql("BEGIN IMMEDIATE")
                    conn.execute(
                        delete(GeminiRequestAttempt).where(
                            GeminiRequestAttempt.requested_at_us < now_us - 2 * DAY_US
                        )
                    )
                    day_count = conn.execute(
                        select(func.count()).select_from(GeminiRequestAttempt).where(
                            GeminiRequestAttempt.requested_at_us >= day_start_us
                        )
                    ).scalar_one()
                    if day_count >= MAX_REQUESTS_PER_UTC_DAY:
                        conn.rollback()
                        reset_at = datetime.fromtimestamp(next_midnight_us / 1_000_000, timezone.utc)
                        raise GeminiLimitError(
                            f"La app alcanzó el máximo de {MAX_REQUESTS_PER_UTC_DAY} solicitudes Gemini de hoy (UTC). "
                            f"Se habilitarán de nuevo a las {reset_at:%H:%M} UTC.",
                            retry_at=reset_at,
                            limit="daily",
                        )

                    recent = conn.execute(
                        select(GeminiRequestAttempt.requested_at_us)
                        .where(GeminiRequestAttempt.requested_at_us > now_us - ROLLING_MINUTE_US)
                        .order_by(GeminiRequestAttempt.requested_at_us)
                    ).scalars().all()
                    last_us = conn.execute(
                        select(func.max(GeminiRequestAttempt.requested_at_us))
                    ).scalar_one()
                    if len(recent) >= MAX_REQUESTS_PER_MINUTE:
                        delay = max(delay, (recent[0] + ROLLING_MINUTE_US + 1 - now_us) / 1_000_000)
                    if last_us is not None:
                        delay = max(
                            delay,
                            (last_us + int(MIN_SECONDS_BETWEEN_REQUESTS * 1_000_000) - now_us) / 1_000_000,
                        )

                    if delay <= 0:
                        conn.execute(
                            GeminiRequestAttempt.__table__.insert().values(requested_at_us=now_us)
                        )
                        conn.commit()
                        return
                    conn.rollback()

                log.info("Gemini rate limit: waiting %.1fs before the next request", delay)
                time.sleep(max(delay, 0.01))


_request_rate_limiter = _RequestRateLimiter()
_runtime_stats_lock = Lock()
_runtime_stats = {"requests": 0, "retries": 0, "fallbacks": 0}


def get_runtime_stats() -> dict[str, int | str]:
    """Return process counters and persistent usage against the hard app limits."""
    with _runtime_stats_lock:
        stats = _runtime_stats.copy()
    stats.update(_request_rate_limiter.usage())
    return stats


def _record_runtime_event(event: str) -> None:
    with _runtime_stats_lock:
        _runtime_stats[event] += 1


def load_model_preferences(db: Session) -> None:
    """Apply persisted UI preferences, falling back to environment defaults."""
    model = db.get(Setting, MODEL_SETTING)
    fallback = db.get(Setting, FALLBACK_MODEL_SETTING)
    settings.gemini_model = model.value if model and model.value else settings.gemini_default_model
    settings.gemini_fallback_model = (
        fallback.value if fallback and fallback.value else settings.gemini_default_fallback_model
    )


def save_model_preferences(db: Session, model: str, fallback_model: str | None) -> None:
    for key, value in ((MODEL_SETTING, model), (FALLBACK_MODEL_SETTING, fallback_model or "")):
        row = db.get(Setting, key)
        if row:
            row.value = value
        else:
            db.add(Setting(key=key, value=value))
    db.commit()
    settings.gemini_model = model
    settings.gemini_fallback_model = fallback_model


def reset_model_preferences(db: Session) -> None:
    for key in (MODEL_SETTING, FALLBACK_MODEL_SETTING):
        row = db.get(Setting, key)
        if row:
            db.delete(row)
    db.commit()
    settings.gemini_model = settings.gemini_default_model
    settings.gemini_fallback_model = settings.gemini_default_fallback_model


class GeminiError(Exception):
    def __init__(
        self,
        message: str,
        retryable: bool,
        *,
        status_code: int | None = None,
        retry_after_seconds: float | None = None,
    ) -> None:
        super().__init__(message)
        self.retryable = retryable
        self.status_code = status_code
        self.retry_after_seconds = retry_after_seconds


class GeminiLimitError(GeminiError):
    """The app's own daily cap is full; this is not a Google API-key failure."""

    def __init__(self, message: str, *, retry_at: datetime, limit: str) -> None:
        super().__init__(message, retryable=False)
        self.retry_at = retry_at
        self.limit = limit


def _client(api_key: str) -> genai.Client:
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=TIMEOUT_MS,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )


def _redact(text: str, api_key: str) -> str:
    return text.replace(api_key, "***") if api_key else text


def _retry_after_seconds(e: errors.APIError) -> float | None:
    headers = getattr(getattr(e, "response", None), "headers", None)
    if not headers:
        return None
    value = next((v for k, v in headers.items() if k.lower() == "retry-after"), None)
    if value is None:
        return None
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        try:
            retry_at = parsedate_to_datetime(str(value))
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=timezone.utc)
            return max(0.0, (retry_at - datetime.now(timezone.utc)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            return None


def _translate(e: Exception, api_key: str) -> GeminiError:
    """Turn any SDK/network exception into a GeminiError that says WHAT failed."""
    if isinstance(e, errors.APIError):
        reason = _redact(f"{e.status or ''}: {e.message or ''}".strip(": "), api_key)[:300]
        log.error("Gemini API error %s - %s", e.code, reason)
        if e.code in (400, 401, 403):
            return GeminiError(
                f"Gemini rejected the request ({e.code}). {reason}",
                retryable=False,
                status_code=e.code,
            )
        return GeminiError(
            f"Gemini API error ({e.code}). {reason}",
            retryable=e.code in RETRYABLE_CODES,
            status_code=e.code,
            retry_after_seconds=_retry_after_seconds(e),
        )
    detail = _redact(f"{type(e).__name__}: {e}", api_key)[:300]
    log.error("Gemini call failed - %s", detail)
    return GeminiError(f"Could not reach the Gemini API ({detail}).", retryable=True)


def _retry_delay(error: GeminiError, retry_index: int) -> float:
    if error.status_code == 429:
        base = settings.gemini_quota_retry_base_seconds
        ceiling = min(base * (2**retry_index), 300.0)
        # Equal jitter keeps quota retries substantially slower than overload retries.
        delay = ceiling / 2 + random.uniform(0, ceiling / 2)
    else:
        base = settings.gemini_retry_base_seconds
        ceiling = min(base * (2**retry_index), 30.0)
        delay = ceiling / 2 + random.uniform(0, ceiling / 2)
    if error.retry_after_seconds is not None:
        delay = max(delay, error.retry_after_seconds)
    return delay


def _with_retries(api_key: str, operation: Callable[[], R], label: str) -> R:
    for attempt in range(settings.gemini_max_attempts):
        try:
            return operation()
        except GeminiLimitError:
            raise
        except Exception as exc:  # noqa: BLE001 - normalize SDK and network errors
            error = _translate(exc, api_key)
            if not error.retryable or attempt + 1 >= settings.gemini_max_attempts:
                raise error from exc
            delay = _retry_delay(error, attempt)
            _record_runtime_event("retries")
            log.warning(
                "Gemini %s failed (attempt %s/%s; status %s); retrying in %.1fs",
                label,
                attempt + 1,
                settings.gemini_max_attempts,
                error.status_code or "network",
                delay,
            )
            time.sleep(delay)


def _generate(api_key: str, contents: list, config: types.GenerateContentConfig | None = None) -> str:
    models = [settings.gemini_model]
    fallback = settings.gemini_fallback_model
    if fallback and fallback not in models:
        models.append(fallback)

    last_error = None
    for model in models:
        def request(model_name=model):
            client = None
            try:
                _request_rate_limiter.wait_for_slot()
                client = _client(api_key)
                _record_runtime_event("requests")
                response = client.models.generate_content(
                    model=model_name, contents=contents, config=config
                )
                return response.text or ""
            finally:
                if client is not None:
                    client.close()

        try:
            return _with_retries(api_key, request, f"model {model}")
        except GeminiError as error:
            last_error = error
            if not error.retryable:
                raise
            if model != models[-1]:
                _record_runtime_event("fallbacks")
                log.warning("Primary Gemini model %s unavailable; trying fallback %s", model, models[-1])
    assert last_error is not None
    raise last_error


def validate_key(api_key: str) -> None:
    """Lightweight request to check that the key works (UC-01)."""
    def request() -> None:
        client = None
        try:
            _request_rate_limiter.wait_for_slot()
            client = _client(api_key)
            _record_runtime_event("requests")
            next(iter(client.models.list()), None)
        finally:
            if client is not None:
                client.close()

    _with_retries(api_key, request, "API-key validation")


def extract_text(api_key: str, data: bytes, mime_type: str) -> str:
    """Send a PDF or image to Gemini and get its text back (UC-04)."""
    part = types.Part.from_bytes(data=data, mime_type=mime_type)
    return _generate(api_key, [part, EXTRACT_PROMPT])


def generate_text(api_key: str, prompt: str) -> str:
    """Plain text answer (summaries, UC-06)."""
    return _generate(api_key, [prompt])


def _strip_fences(text: str) -> str:
    text = text.strip()
    match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, flags=re.DOTALL)
    return match.group(1) if match else text


def generate_json(api_key: str, prompt: str, model_cls: type[T]) -> T:
    """Ask for JSON and validate it against a Pydantic model (UC-05, UC-07)."""
    config = types.GenerateContentConfig(response_mime_type="application/json")
    text = _strip_fences(_generate(api_key, [prompt], config))
    try:
        return model_cls.model_validate(json.loads(text))
    except (ValueError, ValidationError):
        raise GeminiError(
            "Gemini returned an answer in an unexpected format. Try again.", retryable=True
        )
