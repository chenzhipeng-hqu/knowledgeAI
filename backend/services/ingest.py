# backend/services/ingest.py
import uuid
import hashlib
from typing import List, Optional
from backend.database import Database
from backend.services.embedder import Embedder
from backend.services.vectorstore import VectorStore
from backend.config import Settings


class IngestService:
    def __init__(self, db: Database, embedder: Embedder, vectorstore: VectorStore,
                 settings: Settings, llm_service=None):
        self.db = db
        self.embedder = embedder
        self.vectorstore = vectorstore
        self.settings = settings
        self.llm_service = llm_service

    def ingest_text(self, title: str, content: str) -> str:
        doc_id = str(uuid.uuid4())
        file_hash = hashlib.md5(content.encode()).hexdigest()
        with self.db.connect() as conn:
            conn.execute(
                "INSERT INTO documents (id, title, source_path, file_hash) VALUES (?, ?, ?, ?)",
                (doc_id, title, "paste", file_hash)
            )
        try:
            self._index_text(doc_id, content)
        except Exception:
            pass
        return doc_id

    def _index_text(self, doc_id: str, content: str, chunk_size: int = 500):
        chunks = self._split_text(content, chunk_size)
        embeddings = self.embedder.embed_batch(chunks)
        for chunk, embedding in zip(chunks, embeddings):
            chunk_id = str(uuid.uuid4())
            self.vectorstore.add_chunk(chunk_id, doc_id, chunk, embedding)

    def _split_text(self, text: str, chunk_size: int = 500) -> List[str]:
        chunks = []
        start = 0
        while start < len(text):
            end = start + chunk_size
            chunks.append(text[start:end])
            start = end
        return chunks if chunks else [text]

    def ingest_file(self, path: str, title: Optional[str] = None) -> Optional[str]:
        import os
        if not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
        except Exception:
            return None
        doc_title = title or os.path.basename(path)
        doc_id = str(uuid.uuid4())
        file_hash = hashlib.md5(content.encode()).hexdigest()
        with self.db.connect() as conn:
            conn.execute(
                "INSERT INTO documents (id, title, source_path, file_hash) VALUES (?, ?, ?, ?)",
                (doc_id, doc_title, path, file_hash)
            )
        try:
            self._index_text(doc_id, content)
        except Exception:
            pass
        return doc_id

    def ingest_folder(self, path: str) -> List[str]:
        import os
        doc_ids = []
        if not os.path.isdir(path):
            return doc_ids
        for fname in os.listdir(path):
            fpath = os.path.join(path, fname)
            if os.path.isfile(fpath):
                doc_id = self.ingest_file(fpath)
                if doc_id:
                    doc_ids.append(doc_id)
        return doc_ids

    def delete_document(self, doc_id: str):
        self.vectorstore.delete_chunks_by_doc(doc_id)
        with self.db.connect() as conn:
            conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
