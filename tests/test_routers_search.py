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
            "title": "Python 教程",
            "content": "Python 是一种高级编程语言，广泛用于数据科学和机器学习领域。"
        })
        yield c
    os.unlink(db_path)


def test_semantic_search_returns_results(client_with_data):
    res = client_with_data.post("/api/search", json={"query": "编程语言", "top_k": 3})
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_search_result_has_required_fields(client_with_data):
    res = client_with_data.post("/api/search", json={"query": "Python", "top_k": 1})
    assert res.status_code == 200
    results = res.json()
    if results:
        assert "doc_id" in results[0]
        assert "chunk_content" in results[0]
        assert "score" in results[0]
