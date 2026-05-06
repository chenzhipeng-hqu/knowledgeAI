import pytest
import tempfile
import os
from fastapi.testclient import TestClient
from backend.main import create_app


@pytest.fixture
def client():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    app = create_app(db_path=db_path)
    with TestClient(app) as c:
        yield c
    os.unlink(db_path)


def test_ingest_paste(client):
    res = client.post("/api/knowledge/paste", json={
        "title": "测试笔记",
        "content": "这是一段测试内容，用于验证粘贴录入功能是否正常工作。"
    })
    assert res.status_code == 200
    assert "id" in res.json()


def test_list_documents(client):
    client.post("/api/knowledge/paste", json={"title": "笔记A", "content": "内容A"})
    res = client.get("/api/knowledge")
    assert res.status_code == 200
    assert isinstance(res.json(), list)
    assert len(res.json()) >= 1


def test_delete_document(client):
    res = client.post("/api/knowledge/paste", json={"title": "临时", "content": "临时内容"})
    doc_id = res.json()["id"]
    res = client.delete(f"/api/knowledge/{doc_id}")
    assert res.status_code == 200


def test_add_document_to_folder(client):
    folder_res = client.post("/api/folders", json={"name": "测试分类"})
    folder_id = folder_res.json()["id"]
    doc_res = client.post("/api/knowledge/paste", json={"title": "归类文档", "content": "内容"})
    doc_id = doc_res.json()["id"]
    res = client.post(f"/api/knowledge/{doc_id}/folders/{folder_id}")
    assert res.status_code == 200
