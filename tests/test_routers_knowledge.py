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


def test_suggest_returns_tags_and_folders(client):
    doc_res = client.post("/api/knowledge/paste", json={
        "title": "MCU手册", "content": "GD32 ARM Cortex-M4 单片机参考手册"
    })
    doc_id = doc_res.json()["id"]

    res = client.post(f"/api/knowledge/{doc_id}/suggest")

    assert res.status_code == 200
    data = res.json()
    assert "tags" in data
    assert "folders" in data


def test_suggest_returns_404_for_missing_doc(client):
    res = client.post("/api/knowledge/nonexistent-id/suggest")
    assert res.status_code == 404


def test_meta_add_tags(client):
    doc_res = client.post("/api/knowledge/paste", json={
        "title": "测试", "content": "内容"
    })
    doc_id = doc_res.json()["id"]

    res = client.post(f"/api/knowledge/{doc_id}/meta", json={
        "add_tags": ["python", "fastapi"],
        "remove_tags": [],
        "add_folders": [],
        "remove_folders": [],
    })
    assert res.status_code == 200
    assert res.json()["ok"] is True

    docs = client.get("/api/knowledge").json()
    doc = next(d for d in docs if d["id"] == doc_id)
    assert "python" in doc["tags"]
    assert "fastapi" in doc["tags"]


def test_meta_remove_tags(client):
    doc_res = client.post("/api/knowledge/paste", json={
        "title": "测试2", "content": "内容"
    })
    doc_id = doc_res.json()["id"]
    client.post(f"/api/knowledge/{doc_id}/meta", json={
        "add_tags": ["删除测试"], "remove_tags": [], "add_folders": [], "remove_folders": [],
    })

    res = client.post(f"/api/knowledge/{doc_id}/meta", json={
        "add_tags": [], "remove_tags": ["删除测试"], "add_folders": [], "remove_folders": [],
    })
    assert res.status_code == 200

    docs = client.get("/api/knowledge").json()
    doc = next(d for d in docs if d["id"] == doc_id)
    assert "删除测试" not in doc["tags"]


def test_meta_add_folders(client):
    doc_res = client.post("/api/knowledge/paste", json={
        "title": "分类测试", "content": "内容"
    })
    doc_id = doc_res.json()["id"]

    res = client.post(f"/api/knowledge/{doc_id}/meta", json={
        "add_tags": [], "remove_tags": [],
        "add_folders": ["新建分类"],
        "remove_folders": [],
    })
    assert res.status_code == 200

    docs = client.get("/api/knowledge").json()
    doc = next(d for d in docs if d["id"] == doc_id)
    assert "新建分类" in doc["folders"]


def test_meta_remove_folders(client):
    doc_res = client.post("/api/knowledge/paste", json={
        "title": "分类删除测试", "content": "内容"
    })
    doc_id = doc_res.json()["id"]
    client.post(f"/api/knowledge/{doc_id}/meta", json={
        "add_tags": [], "remove_tags": [],
        "add_folders": ["待删除分类"],
        "remove_folders": [],
    })
    res = client.post(f"/api/knowledge/{doc_id}/meta", json={
        "add_tags": [], "remove_tags": [],
        "add_folders": [],
        "remove_folders": ["待删除分类"],
    })
    assert res.status_code == 200

    docs = client.get("/api/knowledge").json()
    doc = next(d for d in docs if d["id"] == doc_id)
    assert "待删除分类" not in doc["folders"]


def test_meta_returns_404_for_missing_doc(client):
    res = client.post("/api/knowledge/nonexistent/meta", json={
        "add_tags": ["x"], "remove_tags": [], "add_folders": [], "remove_folders": [],
    })
    assert res.status_code == 404
