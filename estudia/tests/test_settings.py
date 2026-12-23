from app.services import gemini


def test_no_key_configured(client):
    assert client.get("/settings/api-key").json() == {
        "configured": False, "masked": None, "source": None,
    }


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
