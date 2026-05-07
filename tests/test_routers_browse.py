# tests/test_routers_browse.py
import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.routers.browse import make_browse_router
from fastapi import FastAPI


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(make_browse_router())
    return TestClient(app)


def test_browse_file_returns_path(client):
    with patch("backend.routers.browse._open_file_dialog", return_value="/home/user/doc.pdf"):
        res = client.post("/api/browse/file")
    assert res.status_code == 200
    assert res.json() == {"path": "/home/user/doc.pdf"}


def test_browse_file_returns_empty_on_cancel(client):
    with patch("backend.routers.browse._open_file_dialog", return_value=""):
        res = client.post("/api/browse/file")
    assert res.status_code == 200
    assert res.json() == {"path": ""}


def test_browse_folder_returns_path(client):
    with patch("backend.routers.browse._open_folder_dialog", return_value="/home/user/notes"):
        res = client.post("/api/browse/folder")
    assert res.status_code == 200
    assert res.json() == {"path": "/home/user/notes"}


def test_browse_folder_returns_empty_on_cancel(client):
    with patch("backend.routers.browse._open_folder_dialog", return_value=""):
        res = client.post("/api/browse/folder")
    assert res.status_code == 200
    assert res.json() == {"path": ""}


def test_browse_file_503_when_gui_unavailable(client):
    with patch("backend.routers.browse._open_file_dialog", side_effect=Exception("no display")):
        res = client.post("/api/browse/file")
    assert res.status_code == 503


def test_browse_folder_503_when_gui_unavailable(client):
    with patch("backend.routers.browse._open_folder_dialog", side_effect=Exception("no display")):
        res = client.post("/api/browse/folder")
    assert res.status_code == 503
