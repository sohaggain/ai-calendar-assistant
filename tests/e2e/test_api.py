from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("API_KEY", "test-key")
    from src import main as main_module

    main_module.settings.api_key = "test-key"
    return TestClient(main_module.app)


def test_healthz(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_chat_rejects_missing_api_key(client):
    response = client.post("/chat", json={"message": "Book a meeting with John tomorrow"})
    assert response.status_code == 401


def test_chat_accepts_valid_api_key_and_delegates_to_orchestrator(client):
    with patch("src.main._orchestrator.handle_message") as mock_handle:
        from src.models.schemas import BookingStage, ChatResponse

        mock_handle.return_value = ChatResponse(
            session_id="abc123",
            stage=BookingStage.AWAITING_CONFIRMATION,
            message="Found a slot, please confirm.",
        )

        response = client.post(
            "/chat",
            json={"message": "Book a 30-minute meeting with John tomorrow."},
            headers={"x-api-key": "test-key"},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["stage"] == "awaiting_confirmation"
    assert body["session_id"] == "abc123"
