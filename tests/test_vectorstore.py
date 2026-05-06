# tests/test_vectorstore.py
import pytest
import tempfile
import os
from backend.database import Database
from backend.services.vectorstore import VectorStore


@pytest.fixture
def tmp_db():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    db = Database(db_path)
    yield db
    os.unlink(db_path)


def test_add_and_search_chunk(tmp_db):
    vs = VectorStore(tmp_db)
    doc_id = "doc-1"
    with tmp_db.connect() as conn:
        conn.execute(
            "INSERT INTO documents (id, title, source_path) VALUES (?, ?, ?)",
            (doc_id, "Test Doc", "/tmp/test.txt")
        )
    embedding = [0.1] * 1024
    vs.add_chunk("chunk-1", doc_id, "hello world", embedding)
    results = vs.search([0.1] * 1024, top_k=1)
    assert len(results) == 1
    assert results[0]["chunk_id"] == "chunk-1"
    assert results[0]["doc_id"] == doc_id


def test_delete_chunks_by_doc(tmp_db):
    vs = VectorStore(tmp_db)
    doc_id = "doc-2"
    with tmp_db.connect() as conn:
        conn.execute(
            "INSERT INTO documents (id, title, source_path) VALUES (?, ?, ?)",
            (doc_id, "Test Doc 2", "/tmp/test2.txt")
        )
    vs.add_chunk("chunk-2", doc_id, "some content", [0.2] * 1024)
    vs.delete_chunks_by_doc(doc_id)
    results = vs.search([0.2] * 1024, top_k=5)
    assert all(r["doc_id"] != doc_id for r in results)
