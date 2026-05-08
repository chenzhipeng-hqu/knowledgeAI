# tests/test_routers_folders.py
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


def test_create_folder(client):
    res = client.post("/api/folders", json={"name": "读书笔记"})
    assert res.status_code == 200
    data = res.json()
    assert data["name"] == "读书笔记"
    assert "id" in data


def test_list_folders(client):
    client.post("/api/folders", json={"name": "技术"})
    res = client.get("/api/folders")
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_delete_folder(client):
    res = client.post("/api/folders", json={"name": "临时"})
    folder_id = res.json()["id"]
    res = client.delete(f"/api/folders/{folder_id}")
    assert res.status_code == 200


def test_no_duplicate_folders_when_create_app_called_multiple_times():
    """Regression: calling create_app() multiple times must not accumulate routes,
    which previously caused each POST to insert N rows instead of 1."""
    import tempfile, os
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    try:
        with patch("backend.services.embedder.check_model_ready", return_value=True):
            app1 = create_app(db_path=db_path)
            app2 = create_app(db_path=db_path)  # second call must not accumulate routes

        # Close app1's lifespan to release resources before using app2
        app1.router.routes.clear()  # type: ignore

        with TestClient(app2) as c:
            c.post("/api/folders", json={"name": "测试分类"})
            res = c.get("/api/folders")

        folders = res.json()
        names = [f["name"] for f in folders]
        assert names.count("测试分类") == 1, f"Expected 1 folder, got {len(names)}: {names}"
    finally:
        os.unlink(db_path)
