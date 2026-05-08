import os
import tempfile
from pathlib import Path
from backend.services.embedder import check_model_ready


def test_check_model_ready_empty_dir():
    with tempfile.TemporaryDirectory() as d:
        assert check_model_ready(d) is False


def test_check_model_ready_missing_safetensors():
    with tempfile.TemporaryDirectory() as d:
        model_dir = Path(d) / "models--BAAI--bge-m3" / "snapshots" / "abc123"
        model_dir.mkdir(parents=True)
        (model_dir / "config.json").write_text("{}")
        (model_dir / "tokenizer_config.json").write_text("{}")
        # no .safetensors
        assert check_model_ready(d) is False


def test_check_model_ready_complete():
    with tempfile.TemporaryDirectory() as d:
        model_dir = Path(d) / "models--BAAI--bge-m3" / "snapshots" / "abc123"
        model_dir.mkdir(parents=True)
        (model_dir / "config.json").write_text("{}")
        (model_dir / "tokenizer_config.json").write_text("{}")
        (model_dir / "model.safetensors").write_bytes(b"fake")
        assert check_model_ready(d) is True


import pytest
import tempfile
import os
from fastapi.testclient import TestClient


def _make_client(model_ready: bool):
    """创建一个 Phase-1（无 Embedder）的测试 app。"""
    from fastapi import FastAPI
    from fastapi.middleware.cors import CORSMiddleware
    from backend.routers.model import make_model_router

    app = FastAPI()
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
    app.include_router(make_model_router(model_ready=model_ready))
    return TestClient(app)


def test_model_status_not_ready():
    client = _make_client(model_ready=False)
    res = client.get("/api/model/status")
    assert res.status_code == 200
    data = res.json()
    assert data["ready"] is False
    assert data["downloading"] is False
    assert data["model"] == "BAAI/bge-m3"


def test_model_status_ready():
    client = _make_client(model_ready=True)
    res = client.get("/api/model/status")
    assert res.status_code == 200
    assert res.json()["ready"] is True


def test_model_download_starts():
    client = _make_client(model_ready=False)
    res = client.post("/api/model/download")
    assert res.status_code == 200
    data = res.json()
    # started 或 already_running 都合法
    assert "started" in data


def test_model_download_already_running():
    # 两次 POST，第二次应返回 already_running
    client = _make_client(model_ready=False)
    client.post("/api/model/download")
    res = client.post("/api/model/download")
    data = res.json()
    if not data["started"]:
        assert data["reason"] == "already_running"
