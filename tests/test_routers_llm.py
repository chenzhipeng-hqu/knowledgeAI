# tests/test_routers_llm.py
import pytest
import tempfile
import os
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from backend.main import create_app


@pytest.fixture
def client():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    with patch("backend.services.embedder.check_model_ready", return_value=True):
        app = create_app(db_path=db_path)
    with TestClient(app) as c:
        yield c
    os.unlink(db_path)


PAYLOAD = {
    "llm_mode": "ollama",
    "ollama_base_url": "http://localhost:11434",
    "ollama_model": "llama3",
    "lmstudio_base_url": "http://localhost:1234/v1",
    "lmstudio_model": "local-model",
    "api_base_url": "https://api.example.com",
    "api_key": "",
    "api_model": "test-model",
    "api_type": "auto",
}


def test_llm_test_success(client):
    mock_response = MagicMock()
    mock_response.choices[0].message.content = "ok"
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = mock_response

    with patch("backend.routers.llm.OpenAI", return_value=mock_client):
        res = client.post("/api/llm/test", json=PAYLOAD)

    assert res.status_code == 200
    data = res.json()
    assert data["ok"] is True
    assert data["reply"] == "ok"


def test_llm_test_failure(client):
    with patch("backend.routers.llm.OpenAI", side_effect=Exception("Connection refused")):
        res = client.post("/api/llm/test", json=PAYLOAD)

    assert res.status_code == 200
    data = res.json()
    assert data["ok"] is False
    assert "连接被拒绝" in data["error"]


def test_llm_test_lmstudio_mode(client):
    payload = {**PAYLOAD, "llm_mode": "lmstudio"}
    mock_response = MagicMock()
    mock_response.choices[0].message.content = "hello"
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = mock_response

    with patch("backend.routers.llm.OpenAI", return_value=mock_client) as mock_cls:
        res = client.post("/api/llm/test", json=payload)

    assert res.status_code == 200
    assert res.json()["ok"] is True
    call_kwargs = mock_cls.call_args.kwargs
    assert call_kwargs["base_url"] == "http://localhost:1234/v1"


def test_llm_test_api_mode(client):
    payload = {**PAYLOAD, "llm_mode": "api", "api_key": "test-key"}
    mock_response = MagicMock()
    mock_response.choices[0].message.content = "pong"
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = mock_response

    with patch("backend.routers.llm.OpenAI", return_value=mock_client) as mock_cls:
        res = client.post("/api/llm/test", json=payload)

    assert res.status_code == 200
    assert res.json()["ok"] is True
    call_kwargs = mock_cls.call_args.kwargs
    assert call_kwargs["api_key"] == "test-key"


def test_llm_test_error_truncated(client):
    long_error = "x" * 300
    with patch("backend.routers.llm.OpenAI", side_effect=Exception(long_error)):
        res = client.post("/api/llm/test", json=PAYLOAD)

    assert res.status_code == 200
    data = res.json()
    assert data["ok"] is False
    assert len(data["error"]) <= 200


def test_llm_test_unknown_mode(client):
    payload = {**PAYLOAD, "llm_mode": "unknown"}
    res = client.post("/api/llm/test", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["ok"] is False
    assert "unknown llm_mode" in data["error"]


def test_llm_test_api_key_redacted_in_error(client):
    payload = {**PAYLOAD, "llm_mode": "api", "api_key": "secret-key-12345"}
    with patch("backend.routers.llm.OpenAI", side_effect=Exception("Auth failed with secret-key-12345")):
        res = client.post("/api/llm/test", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["ok"] is False
    assert "secret-key-12345" not in data["error"]
    assert "[REDACTED]" in data["error"]


def test_llm_test_anthropic_success(client):
    payload = {
        **PAYLOAD,
        "llm_mode": "api",
        "api_base_url": "https://api.anthropic.com",
        "api_key": "sk-ant-test",
        "api_model": "claude-sonnet-4-6",
        "api_type": "anthropic",
    }
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"content": [{"text": "Hello!"}]}
    mock_response.raise_for_status = MagicMock()

    with patch("backend.routers.llm.httpx.post", return_value=mock_response):
        res = client.post("/api/llm/test", json=payload)

    assert res.status_code == 200
    data = res.json()
    assert data["ok"] is True
    assert data["reply"] == "Hello!"
    assert data["detected_type"] == "anthropic"


def test_llm_test_anthropic_failure(client):
    payload = {
        **PAYLOAD,
        "llm_mode": "api",
        "api_type": "anthropic",
        "api_key": "bad-key",
    }
    with patch("backend.routers.llm.httpx.post", side_effect=Exception("Auth error")):
        res = client.post("/api/llm/test", json=payload)

    assert res.status_code == 200
    data = res.json()
    assert data["ok"] is False
    assert "Auth error" in data["error"]


def test_llm_test_auto_detects_anthropic_url(client):
    payload = {
        **PAYLOAD,
        "llm_mode": "api",
        "api_base_url": "https://api.anthropic.com/v1",
        "api_type": "auto",
    }
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"content": [{"text": "ok"}]}
    mock_response.raise_for_status = MagicMock()

    with patch("backend.routers.llm.httpx.post", return_value=mock_response):
        res = client.post("/api/llm/test", json=payload)

    assert res.status_code == 200
    data = res.json()
    assert data["ok"] is True
    assert data["detected_type"] == "anthropic"


def test_llm_test_auto_detects_openai_url(client):
    payload = {**PAYLOAD, "llm_mode": "api", "api_type": "auto"}
    mock_response = MagicMock()
    mock_response.choices[0].message.content = "ok"
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = mock_response

    with patch("backend.routers.llm.OpenAI", return_value=mock_client):
        res = client.post("/api/llm/test", json=payload)

    assert res.status_code == 200
    data = res.json()
    assert data["ok"] is True
    assert data["detected_type"] == "openai"
