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


@pytest.fixture(autouse=True)
def no_retry_waits(monkeypatch):
    monkeypatch.setattr(gemini.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(gemini.random, "uniform", lambda low, high: low)
    monkeypatch.setattr(gemini, "_request_rate_limiter", gemini._RequestRateLimiter())


def patch_client(monkeypatch, behaviour):
    monkeypatch.setattr(gemini, "_client", lambda key: FakeClient(behaviour))


def test_sdk_internal_retries_are_disabled(monkeypatch):
    seen = {}
    monkeypatch.setattr(gemini.genai, "Client", lambda **kwargs: seen.update(kwargs) or object())
    gemini._client("key")
    assert seen["http_options"].retry_options.attempts == 1


def test_rate_limiter_spaces_requests_to_at_most_four_per_minute(monkeypatch):
    now = [0.0]
    monkeypatch.setattr(gemini.time, "monotonic", lambda: now[0])

    def advance_clock(seconds):
        now[0] += seconds

    monkeypatch.setattr(gemini.time, "sleep", advance_clock)
    limiter = gemini._RequestRateLimiter()
    request_starts = []

    for _ in range(9):
        limiter.wait_for_slot()
        request_starts.append(now[0])

    assert request_starts == pytest.approx([index * (60.1 / 4) for index in range(9)])
    assert all(
        request_starts[index + 4] - request_starts[index] > 60
        for index in range(len(request_starts) - 4)
    )


def test_key_validation_and_generation_both_take_rate_limiter_slots(monkeypatch):
    requests = []

    class CountingLimiter:
        def wait_for_slot(self):
            requests.append("slot")

    monkeypatch.setattr(gemini, "_request_rate_limiter", CountingLimiter())
    patch_client(monkeypatch, lambda kwargs: iter([object()]) if "model" not in kwargs else Resp("ok"))

    gemini.generate_text("key", "prompt")
    gemini.validate_key("key")

    assert requests == ["slot", "slot"]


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


@pytest.mark.parametrize("code", [400, 401])
def test_bad_request_and_auth_errors_are_never_retried(monkeypatch, code):
    calls = 0

    def raise_it(kwargs):
        nonlocal calls
        calls += 1
        raise api_error(code)

    monkeypatch.setattr(gemini.settings, "gemini_max_attempts", 4)
    patch_client(monkeypatch, raise_it)
    with pytest.raises(gemini.GeminiError):
        gemini.generate_text("key", "hi")
    assert calls == 1


def test_retry_after_seconds_are_respected(monkeypatch):
    before = gemini.get_runtime_stats()
    delays = []
    now = [0.0]
    monkeypatch.setattr(gemini.time, "monotonic", lambda: now[0])

    def advance_clock(seconds):
        delays.append(seconds)
        now[0] += seconds

    monkeypatch.setattr(gemini.time, "sleep", advance_clock)
    monkeypatch.setattr(gemini.settings, "gemini_max_attempts", 2)
    response = type("Response", (), {"headers": {"Retry-After": "47"}})()
    error = errors.ClientError(429, {"error": {"message": "quota"}}, response)
    calls = 0

    def retry_once(kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise error
        return Resp("ok")

    patch_client(monkeypatch, retry_once)
    assert gemini.generate_text("key", "hi") == "ok"
    assert delays == [47.0]
    assert calls == 2
    after = gemini.get_runtime_stats()
    assert after["requests"] - before["requests"] == 2
    assert after["retries"] - before["retries"] == 1


def test_overload_backoff_is_shorter_than_quota_backoff(monkeypatch):
    overload = gemini._retry_delay(gemini.GeminiError("busy", True, status_code=503), 0)
    quota = gemini._retry_delay(gemini.GeminiError("quota", True, status_code=429), 0)
    assert overload < quota


def test_fallback_model_is_used_after_primary_transient_failure(monkeypatch):
    before = gemini.get_runtime_stats()
    monkeypatch.setattr(gemini.settings, "gemini_model", "primary")
    monkeypatch.setattr(gemini.settings, "gemini_fallback_model", "backup")
    monkeypatch.setattr(gemini.settings, "gemini_max_attempts", 1)
    models = []

    class ModelClient(FakeClient):
        def __init__(self):
            self.models = self

        def generate_content(self, **kwargs):
            models.append(kwargs["model"])
            if kwargs["model"] == "primary":
                raise api_error(503)
            return Resp("backup response")

        def close(self):
            pass

    monkeypatch.setattr(gemini, "_client", lambda key: ModelClient())
    assert gemini.generate_text("key", "hi") == "backup response"
    assert models == ["primary", "backup"]
    after = gemini.get_runtime_stats()
    assert after["requests"] - before["requests"] == 2
    assert after["fallbacks"] - before["fallbacks"] == 1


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
