# tests/test_routers_settings.py
import pytest
import tempfile
import os
from unittest.mock import patch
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


def test_get_settings_has_api_type(client):
    res = client.get("/api/settings")
    assert res.status_code == 200
    assert "api_type" in res.json()
    assert res.json()["api_type"] in ("auto", "openai", "anthropic")


def test_save_and_reload_api_type(client):
    payload = client.get("/api/settings").json()
    payload["api_type"] = "anthropic"
    res = client.post("/api/settings", json=payload)
    assert res.status_code == 200
    assert res.json()["ok"] is True
    res2 = client.get("/api/settings")
    assert res2.json()["api_type"] == "anthropic"
