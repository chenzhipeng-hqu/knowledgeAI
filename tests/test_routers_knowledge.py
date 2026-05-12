import pytest
import tempfile
import os
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from backend.main import create_app
from backend.services.ingest import IngestService
from backend.database import Database
from backend.services.vectorstore import VectorStore


def _make_ingest_svc(tmp_path):
    """Helper: IngestService with mocked embedder and real DB."""
    db = Database(str(tmp_path / "k.db"))
    vs = VectorStore(db)
    embedder = MagicMock()
    embedder.embed_batch.side_effect = lambda texts: [[0.1] * 10] * len(texts)
    settings = MagicMock()
    settings.chunk_size = 512
    settings.chunk_overlap = 64
    return IngestService(db=db, embedder=embedder, vectorstore=vs, settings=settings)


def test_ingest_folder_parallel_basic(tmp_path):
    (tmp_path / "a.txt").write_text("word " * 100)
    (tmp_path / "b.txt").write_text("other " * 100)
    svc = _make_ingest_svc(tmp_path)

    events = list(svc.ingest_folder_parallel(str(tmp_path)))
    types = [e["type"] for e in events]

    assert events[0]["type"] == "scan"
    assert events[0]["total"] == 2
    assert types.count("start") == 2
    assert types.count("done") == 2
    assert "embedding" in types
    assert types[-1] == "finish"
    assert events[-1]["count"] == 2
    assert events[-1]["skipped"] == 0

    # Verify documents are in the DB
    with svc.db.connect() as conn:
        rows = conn.execute("SELECT id FROM documents").fetchall()
    assert len(rows) == 2


def test_ingest_folder_parallel_skip_duplicate(tmp_path):
    (tmp_path / "dup.txt").write_text("word " * 100)
    svc = _make_ingest_svc(tmp_path)

    # First ingest
    list(svc.ingest_folder_parallel(str(tmp_path)))
    # Second ingest of same folder
    events = list(svc.ingest_folder_parallel(str(tmp_path)))
    types = [e["type"] for e in events]

    assert "skip" in types
    skip_evt = next(e for e in events if e["type"] == "skip")
    assert skip_evt["reason"] == "已存在"
    assert events[-1]["skipped"] == 1
    assert events[-1]["count"] == 0


def test_ingest_folder_parallel_empty_dir(tmp_path):
    svc = _make_ingest_svc(tmp_path)
    events = list(svc.ingest_folder_parallel(str(tmp_path)))
    assert events[0]["type"] == "scan"
    assert events[0]["total"] == 0
    assert events[-1]["type"] == "finish"
    assert events[-1]["count"] == 0


def test_ingest_folder_parallel_missing_dir(tmp_path):
    svc = _make_ingest_svc(tmp_path)
    events = list(svc.ingest_folder_parallel(str(tmp_path / "nonexistent")))
    assert events[0]["type"] == "error"
    assert "不存在" in events[0]["reason"]


def test_ingest_folder_parallel_embed_failure_rollback(tmp_path):
    (tmp_path / "c.txt").write_text("word " * 100)
    db = Database(str(tmp_path / "k.db"))
    vs = VectorStore(db)
    embedder = MagicMock()
    embedder.embed_batch.side_effect = RuntimeError("GPU OOM")
    settings = MagicMock()
    settings.chunk_size = 512
    settings.chunk_overlap = 64
    svc = IngestService(db=db, embedder=embedder, vectorstore=vs, settings=settings)

    events = list(svc.ingest_folder_parallel(str(tmp_path)))
    types = [e["type"] for e in events]
    assert "error" in types
    # Verify document was rolled back from DB
    with db.connect() as conn:
        rows = conn.execute("SELECT id FROM documents").fetchall()
    assert len(rows) == 0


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


def test_ingest_folder_parallel_skip_empty_parse(tmp_path):
    (tmp_path / "empty.txt").write_text("some content")
    svc = _make_ingest_svc(tmp_path)

    with patch("backend.services.ingest.parse_file", return_value="   "):
        events = list(svc.ingest_folder_parallel(str(tmp_path)))

    types = [e["type"] for e in events]
    assert "skip" in types
    skip_evt = next(e for e in events if e["type"] == "skip")
    assert skip_evt["reason"] == "解析为空"
    assert events[-1]["count"] == 0


def test_folder_stream_endpoint(tmp_path, client):
    """Stream endpoint yields scan, start, embedding, done, finish events as SSE."""
    (tmp_path / "x.txt").write_text("content word " * 50)

    with patch("backend.services.ingest.IngestService.ingest_folder_parallel") as mock_gen:
        mock_gen.return_value = iter([
            {"type": "scan", "total": 1, "path": str(tmp_path)},
            {"type": "start", "file": "x.txt", "index": 1, "total": 1},
            {"type": "embedding", "chunks": 3},
            {"type": "done", "file": "x.txt", "index": 1, "total": 1, "doc_id": "abc"},
            {"type": "finish", "count": 1, "skipped": 0, "total": 1},
        ])
        res = client.post(
            "/api/knowledge/folder-path/stream",
            json={"path": str(tmp_path), "recursive": False}
        )

    assert res.status_code == 200
    assert "text/event-stream" in res.headers["content-type"]
    lines = [l for l in res.text.splitlines() if l.startswith("data: ")]
    import json
    events = [json.loads(l[6:]) for l in lines]
    types = [e["type"] for e in events]
    assert types == ["scan", "start", "embedding", "done", "finish"]
