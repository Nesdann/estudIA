from datetime import datetime, timezone

from app.db import engine
from app.models import GeminiRequestAttempt
from app.services import gemini
from app.config import settings


def test_no_key_configured(client):
    assert client.get("/settings/api-key").json() == {
        "configured": False, "masked": None, "source": None,
    }


def test_gemini_progress_endpoint_returns_non_sensitive_counters(client):
    response = client.get("/settings/gemini-progress")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "requests", "retries", "fallbacks", "minute_requests", "minute_limit",
        "daily_requests", "daily_limit", "next_request_at", "daily_reset_at",
    }
    assert body["minute_requests"] == 0
    assert body["minute_limit"] == 4
    assert body["daily_requests"] == 0
    assert body["daily_limit"] == 19


def test_daily_limit_blocks_key_validation_with_retry_after(client):
    now = datetime.now(timezone.utc)
    requested_at_us = int(now.timestamp() * 1_000_000)
    with engine.begin() as conn:
        conn.execute(
            GeminiRequestAttempt.__table__.insert(),
            [{"requested_at_us": requested_at_us - index} for index in range(19)],
        )

    response = client.put("/settings/api-key", json={"api_key": "valid-looking-key-123"})

    assert response.status_code == 429
    assert int(response.headers["retry-after"]) > 0
    assert "19" in response.json()["detail"]
    assert client.get("/settings/api-key").json()["configured"] is False


def test_save_valid_key_and_mask_it(client, monkeypatch):
    monkeypatch.setattr(gemini, "validate_key", lambda k: None)
    r = client.put("/settings/api-key", json={"api_key": "AIzaSyABCDEFGHIJKLMNOP1234"})
    assert r.status_code == 200
    body = r.json()
    assert body["configured"] and body["source"] == "database"
    assert "ABCDEFGH" not in body["masked"]  # never returned in full
    assert body["masked"].endswith("1234")


def test_invalid_key_is_not_saved(client, monkeypatch):
    def bad(k):
        raise gemini.GeminiError("The API key is invalid.", retryable=False)

    monkeypatch.setattr(gemini, "validate_key", bad)
    r = client.put("/settings/api-key", json={"api_key": "not-a-real-key-123"})
    assert r.status_code == 400
    assert client.get("/settings/api-key").json()["configured"] is False


def test_connection_error_returns_503(client, monkeypatch):
    def down(k):
        raise gemini.GeminiError("Could not reach the Gemini API.", retryable=True)

    monkeypatch.setattr(gemini, "validate_key", down)
    assert client.put("/settings/api-key", json={"api_key": "some-key-1234567"}).status_code == 503


def test_delete_key(client, monkeypatch):
    monkeypatch.setattr(gemini, "validate_key", lambda k: None)
    client.put("/settings/api-key", json={"api_key": "AIzaSyABCDEFGHIJKLMNOP1234"})
    assert client.delete("/settings/api-key").status_code == 204
    assert client.get("/settings/api-key").json()["configured"] is False


def test_model_config_shows_active_default_and_persists_ui_choice(client):
    initial = client.get("/settings/gemini-model")
    assert initial.status_code == 200
    assert initial.json()["model"] == settings.gemini_default_model
    assert initial.json()["source"] == "environment/default"

    saved = client.put(
        "/settings/gemini-model",
        json={"model": "gemini-test-primary", "fallback_model": "gemini-test-backup"},
    )
    assert saved.status_code == 200
    assert saved.json() == {
        "model": "gemini-test-primary",
        "fallback_model": "gemini-test-backup",
        "source": "database",
    }
    assert settings.gemini_model == "gemini-test-primary"
    assert settings.gemini_fallback_model == "gemini-test-backup"


def test_model_config_reset_and_validation(client):
    assert client.put(
        "/settings/gemini-model", json={"model": "primary", "fallback_model": "primary"}
    ).status_code == 422
    assert client.put("/settings/gemini-model", json={"model": "   "}).status_code == 422

    client.put("/settings/gemini-model", json={"model": "custom-model"})
    reset = client.delete("/settings/gemini-model")
    assert reset.status_code == 200
    assert reset.json()["model"] == settings.gemini_default_model
    assert reset.json()["fallback_model"] == settings.gemini_default_fallback_model
    assert reset.json()["source"] == "environment/default"


def test_question_score_weights_default_save_and_reset(client):
    initial = client.get("/settings/question-score")
    assert initial.status_code == 200
    assert initial.json() == {
        "recency_weight": 15.0,
        "frequency_weight": 75.0,
        "coverage_weight": 10.0,
        "source": "default",
    }

    saved = client.put(
        "/settings/question-score",
        json={"recency_weight": 20, "frequency_weight": 60, "coverage_weight": 20},
    )
    assert saved.status_code == 200
    assert saved.json() == {
        "recency_weight": 20.0,
        "frequency_weight": 60.0,
        "coverage_weight": 20.0,
        "source": "database",
    }
    assert client.get("/settings/question-score").json() == saved.json()

    reset = client.delete("/settings/question-score")
    assert reset.status_code == 200
    assert reset.json() == initial.json()


def test_question_score_weights_require_valid_percentages_summing_to_100(client):
    assert client.put(
        "/settings/question-score",
        json={"recency_weight": 30, "frequency_weight": 50, "coverage_weight": 19},
    ).status_code == 422
    assert client.put(
        "/settings/question-score",
        json={"recency_weight": -1, "frequency_weight": 81, "coverage_weight": 20},
    ).status_code == 422


def test_settings_ui_loads_current_model_and_score_weight_controls(client):
    page = client.get("/ui")
    script = client.get("/frontend/spa.js?v=20261229-topic-frequency")

    assert page.status_code == 200
    assert b"spa.js?v=20261230-i18n-v6" in page.content
    assert b"i18n.js?v=20261230-i18n-v6" in page.content
    assert b"data-language-picker" in page.content
    assert script.status_code == 200
    assert b"Modelo principal" in script.content
    assert b"Modelo alternativo" in script.content
    assert b"Pesos del ranking" in script.content
    assert b"saveQuestionScoreWeights" in script.content
    assert b"resetQuestionScoreWeights" in script.content
    assert b"estudia.questionScoreWeightsUpdated" in script.content
    assert b"Buscar preguntas repetidas" in script.content
    assert b"Restaurar pesos 75/15/10" in script.content
    assert b"reintentos" in script.content
    assert b"geminiProgress" in script.content
    assert b"Uso y l\xc3\xadmites de Gemini" in script.content
    assert b"loadGeminiUsage" in script.content


def test_language_translation_script_is_served(client):
    response = client.get("/frontend/i18n.js?v=20261230-i18n-v6")

    assert response.status_code == 200
    assert b"From study materials" in response.content
    assert b"localStorage" in response.content
    assert b"estudia:language-changed" in response.content
