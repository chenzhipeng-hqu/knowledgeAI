import pytest
import tempfile
import os
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.main import create_app


@pytest.fixture
def client_with_data():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    with patch("backend.services.embedder.check_model_ready", return_value=True):
        app = create_app(db_path=db_path)
    with TestClient(app) as c:
        c.post("/api/knowledge/paste", json={
            "title": "RAG 介绍",
            "content": "RAG 是检索增强生成技术，结合了检索系统和语言模型。"
        })
        yield c
    os.unlink(db_path)


def test_chat_endpoint_exists(client_with_data):
    res = client_with_data.post("/api/chat", json={
        "message": "什么是 RAG？",
        "history": []
    })
    assert res.status_code in (200, 500, 503)


def test_chat_sources_endpoint(client_with_data):
    res = client_with_data.post("/api/chat/sources", json={
        "message": "RAG 技术",
        "history": []
    })
    assert res.status_code == 200
    assert isinstance(res.json(), list)
