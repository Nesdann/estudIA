"""Everything that talks to Gemini lives here (NFR-11)."""
import json
import logging
import re
from typing import TypeVar

from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from ..config import settings

RETRYABLE_CODES = {429, 500, 502, 503, 504}
TIMEOUT_MS = 120_000

EXTRACT_PROMPT = (
    "Transcribe ALL the text of this document faithfully. "
    "Keep the structure (titles, lists, tables) using Markdown. "
    "Do not summarize, do not add comments, do not translate. "
    "If there is no readable text, answer with an empty response."
)

T = TypeVar("T", bound=BaseModel)

log = logging.getLogger("estudia.gemini")


class GeminiError(Exception):
    def __init__(self, message: str, retryable: bool) -> None:
        super().__init__(message)
        self.retryable = retryable


def _client(api_key: str) -> genai.Client:
    return genai.Client(
        api_key=api_key, http_options=types.HttpOptions(timeout=TIMEOUT_MS)
    )


def _redact(text: str, api_key: str) -> str:
    return text.replace(api_key, "***") if api_key else text


def _translate(e: Exception, api_key: str) -> GeminiError:
    """Turn any SDK/network exception into a GeminiError that says WHAT failed."""
    if isinstance(e, errors.APIError):
        reason = _redact(f"{e.status or ''}: {e.message or ''}".strip(": "), api_key)[:300]
        log.error("Gemini API error %s - %s", e.code, reason)
        if e.code in (400, 401, 403):
            return GeminiError(
                f"Gemini rejected the request ({e.code}). {reason}", retryable=False
            )
        return GeminiError(
            f"Gemini API error ({e.code}). {reason}", retryable=e.code in RETRYABLE_CODES
        )
    detail = _redact(f"{type(e).__name__}: {e}", api_key)[:300]
    log.error("Gemini call failed - %s", detail)
    return GeminiError(f"Could not reach the Gemini API ({detail}).", retryable=True)


def _generate(api_key: str, contents: list, config: types.GenerateContentConfig | None = None) -> str:
    client = None
    try:
        client = _client(api_key)
        response = client.models.generate_content(
            model=settings.gemini_model, contents=contents, config=config
        )
        return response.text or ""
    except Exception as e:  # noqa: BLE001 - everything is translated to GeminiError
        raise _translate(e, api_key)
    finally:
        if client is not None:
            client.close()


def validate_key(api_key: str) -> None:
    """Lightweight request to check that the key works (UC-01)."""
    client = None
    try:
        client = _client(api_key)
        next(iter(client.models.list()), None)
    except Exception as e:  # noqa: BLE001
        raise _translate(e, api_key)
    finally:
        if client is not None:
            client.close()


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
