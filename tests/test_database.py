import pytest
import sqlite3
import tempfile
import os
from backend.database import Database


def test_database_creates_tables():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    try:
        db = Database(db_path)
        conn = sqlite3.connect(db_path)
        cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row[0] for row in cursor.fetchall()}
        conn.close()
        assert "documents" in tables
        assert "chunks" in tables
        assert "folders" in tables
        assert "document_folders" in tables
        assert "tags" in tables
        assert "document_tags" in tables
        assert "meta" in tables
    finally:
        os.unlink(db_path)


def test_meta_sets_and_gets():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    try:
        db = Database(db_path)
        db.set_meta("embedding_model", "bge-m3")
        assert db.get_meta("embedding_model") == "bge-m3"
    finally:
        os.unlink(db_path)


def test_meta_get_missing_returns_none():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    try:
        db = Database(db_path)
        assert db.get_meta("nonexistent") is None
    finally:
        os.unlink(db_path)
