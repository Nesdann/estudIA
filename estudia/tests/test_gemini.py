"""Tests the real Gemini module with real google-genai exception classes."""
import pytest
from google.genai import errors
from pydantic import BaseModel

from app.services import gemini


class Out(BaseModel):
    value: int


class FakeModels:
    def __init__(self, behaviour):
        self.behaviour = behaviour

    def generate_content(self, **kwargs):
        return self.behaviour(kwargs)

    def list(self):
        return self.behaviour({})


class FakeClient:
    def __init__(self, behaviour):
        self.models = FakeModels(behaviour)

    def close(self):
        pass


class Resp:
    def __init__(self, text):
        self.text = text


def patch_client(monkeypatch, behaviour):
    monkeypatch.setattr(gemini, "_client", lambda key: FakeClient(behaviour))


def api_error(code):
    return errors.ClientError(code, {"error": {"message": "x", "status": "S"}})


@pytest.mark.parametrize("code,retryable", [(429, True), (503, True), (400, False), (403, False)])
def test_api_errors_are_classified(monkeypatch, code, retryable):
    def raise_it(kwargs):
        raise api_error(code)

    patch_client(monkeypatch, raise_it)
    with pytest.raises(gemini.GeminiError) as exc:
        gemini.generate_text("key", "hi")
    assert exc.value.retryable is retryable


def test_network_error_is_retryable(monkeypatch):
    def raise_it(kwargs):
        raise ConnectionError("no internet")

    patch_client(monkeypatch, raise_it)
    with pytest.raises(gemini.GeminiError) as exc:
        gemini.generate_text("key", "hi")
    assert exc.value.retryable is True


@pytest.mark.parametrize("text", ['{"value": 3}', '```json\n{"value": 3}\n```', '```\n{"value": 3}\n```'])
def test_json_with_or_without_fences(monkeypatch, text):
    patch_client(monkeypatch, lambda kwargs: Resp(text))
    assert gemini.generate_json("key", "p", Out).value == 3


@pytest.mark.parametrize("text", ["not json", '{"value": "abc"}', "", "[]"])
def test_invalid_json_is_a_retryable_error(monkeypatch, text):
    patch_client(monkeypatch, lambda kwargs: Resp(text))
    with pytest.raises(gemini.GeminiError) as exc:
        gemini.generate_json("key", "p", Out)
    assert exc.value.retryable is True


def test_json_mode_is_requested(monkeypatch):
    seen = {}

    def capture(kwargs):
        seen.update(kwargs)
        return Resp('{"value": 1}')

    patch_client(monkeypatch, capture)
    gemini.generate_json("key", "p", Out)
    assert seen["config"].response_mime_type == "application/json"


def test_extract_text_sends_the_file_and_the_prompt(monkeypatch):
    seen = {}

    def capture(kwargs):
        seen.update(kwargs)
        return Resp("transcribed")

    patch_client(monkeypatch, capture)
    assert gemini.extract_text("key", b"%PDF-1.4", "application/pdf") == "transcribed"
    assert len(seen["contents"]) == 2


def test_client_stays_open_during_request_and_closes_afterward(monkeypatch):
    state = {"closed": False}

    class LifecycleClient(FakeClient):
        def close(self):
            state["closed"] = True

    def request(kwargs):
        assert not state["closed"]
        return Resp("response")

    monkeypatch.setattr(gemini, "_client", lambda key: LifecycleClient(request))
    assert gemini.generate_text("key", "prompt") == "response"
    assert state["closed"]


def test_validate_key(monkeypatch):
    patch_client(monkeypatch, lambda kwargs: iter([object()]))
    gemini.validate_key("good")

    def bad(kwargs):
        raise api_error(400)

    patch_client(monkeypatch, bad)
    with pytest.raises(gemini.GeminiError) as exc:
        gemini.validate_key("bad")
    assert exc.value.retryable is False


def test_network_error_message_says_what_failed_and_hides_the_key(monkeypatch):
    def raise_it(kwargs):
        raise ConnectionError("cannot connect, key=SECRETKEY123456")

    patch_client(monkeypatch, raise_it)
    with pytest.raises(gemini.GeminiError) as exc:
        gemini.generate_text("SECRETKEY123456", "hi")
    msg = str(exc.value)
    assert "ConnectionError" in msg and "SECRETKEY123456" not in msg


def test_api_error_message_includes_google_reason(monkeypatch):
    def raise_it(kwargs):
        raise errors.ClientError(
            401, {"error": {"message": "token type unsupported", "status": "UNAUTHENTICATED"}}
        )

    patch_client(monkeypatch, raise_it)
    with pytest.raises(gemini.GeminiError) as exc:
        gemini.validate_key("AQ.somekey")
    assert "401" in str(exc.value) and "UNAUTHENTICATED" in str(exc.value)
    assert exc.value.retryable is False
