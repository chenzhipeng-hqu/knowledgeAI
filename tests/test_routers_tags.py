# tests/test_routers_tags.py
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


def test_create_tag(client):
    res = client.post("/api/tags", json={"name": "Python"})
    assert res.status_code == 200
    assert res.json()["name"] == "Python"


def test_list_tags(client):
    client.post("/api/tags", json={"name": "LLM"})
    res = client.get("/api/tags")
    assert res.status_code == 200
    names = [t["name"] for t in res.json()]
    assert "LLM" in names


def test_delete_tag(client):
    res = client.post("/api/tags", json={"name": "临时标签"})
    tag_id = res.json()["id"]
    res = client.delete(f"/api/tags/{tag_id}")
    assert res.status_code == 200
