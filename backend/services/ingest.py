# backend/services/ingest.py
import logging
import uuid
import hashlib
from pathlib import Path
from typing import List, Optional
from backend.database import Database
from backend.services.embedder import Embedder
from backend.services.vectorstore import VectorStore
from backend.config import Settings
from backend.services.parsers import parse_file

logger = logging.getLogger("knowledgeai.ingest")

SUPPORTED_EXTENSIONS = {
    ".txt", ".md", ".pdf", ".docx", ".doc",
    ".xlsx", ".xls", ".csv", ".html", ".htm",
    ".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff"
}


class IngestService:
    def __init__(self, db: Database, embedder: Embedder, vectorstore: VectorStore,
                 settings: Settings, llm_service=None):
        self.db = db
        self.embedder = embedder
        self.vectorstore = vectorstore
        self.settings = settings
        self.llm_service = llm_service

    def ingest_text(self, title: str, content: str) -> str:
        logger.info("粘贴文字入库: title=%s, 字数=%d", title, len(content))
        doc_id = str(uuid.uuid4())
        file_hash = hashlib.md5(content.encode()).hexdigest()
        with self.db.connect() as conn:
            existing = conn.execute(
                "SELECT id, title FROM documents WHERE file_hash = ?", (file_hash,)
            ).fetchone()
            if existing:
                raise ValueError(f"内容已存在（标题：{existing['title']}）")
            conn.execute(
                "INSERT INTO documents (id, title, source_path, file_hash) VALUES (?, ?, ?, ?)",
                (doc_id, title, "paste", file_hash)
            )
        try:
            self._index_text(doc_id, content)
            logger.info("粘贴文字索引完成: doc_id=%s", doc_id)
        except Exception as e:
            logger.error("粘贴文字索引失败: %s", e)
        return doc_id

    def _index_text(self, doc_id: str, content: str):
        chunks = self._split_text(content, self.settings.chunk_size, self.settings.chunk_overlap)
        logger.info("切片数量: %d（chunk_size=%d, overlap=%d）", len(chunks), self.settings.chunk_size, self.settings.chunk_overlap)
        embeddings = self.embedder.embed_batch(chunks)
        for chunk, embedding in zip(chunks, embeddings):
            chunk_id = str(uuid.uuid4())
            self.vectorstore.add_chunk(chunk_id, doc_id, chunk, embedding)

    def _split_text(self, text: str, chunk_size: int = 512, chunk_overlap: int = 64) -> List[str]:
        words = text.split()
        if not words:
            return [text] if text else []
        chunks = []
        start = 0
        while start < len(words):
            end = start + chunk_size
            chunk = " ".join(words[start:end])
            chunks.append(chunk)
            start = end - chunk_overlap
            if start >= len(words):
                break
        return chunks if chunks else [text]

    def ingest_file(self, path: str, title: Optional[str] = None) -> Optional[str]:
        p = Path(path)
        logger.info("开始索引文件: %s", path)
        if not p.exists():
            logger.warning("文件不存在: %s", path)
            return None
        content = parse_file(path, self.llm_service)
        if not content.strip():
            logger.warning("文件解析结果为空: %s", path)
            return None
        logger.info("文件解析完成: %s，字数=%d", p.name, len(content))
        doc_title = title or p.name
        doc_id = str(uuid.uuid4())
        file_hash = hashlib.md5(content.encode()).hexdigest()
        with self.db.connect() as conn:
            existing = conn.execute(
                "SELECT id, title FROM documents WHERE source_path = ? OR file_hash = ?",
                (path, file_hash)
            ).fetchone()
            if existing:
                raise ValueError(f"文件已存在（标题：{existing['title']}）")
            conn.execute(
                "INSERT INTO documents (id, title, source_path, file_hash) VALUES (?, ?, ?, ?)",
                (doc_id, doc_title, path, file_hash)
            )
        try:
            self._index_text(doc_id, content)
            logger.info("文件索引完成: %s doc_id=%s", p.name, doc_id)
        except ValueError:
            raise
        except Exception as e:
            logger.error("文件索引失败: %s 错误: %s", path, e)
        return doc_id

    def ingest_folder(self, path: str) -> List[str]:
        folder = Path(path)
        if not folder.is_dir():
            logger.warning("文件夹不存在: %s", path)
            return []
        logger.info("扫描文件夹: %s", path)
        doc_ids = []
        skipped = 0
        for fpath in folder.rglob("*"):
            if fpath.is_file() and fpath.suffix.lower() in SUPPORTED_EXTENSIONS:
                try:
                    doc_id = self.ingest_file(str(fpath))
                    if doc_id:
                        doc_ids.append(doc_id)
                except ValueError:
                    logger.info("跳过重复文件: %s", fpath.name)
                    skipped += 1
        logger.info("文件夹扫描完成: %s，成功索引 %d 个，跳过重复 %d 个", path, len(doc_ids), skipped)
        return doc_ids

    def delete_document(self, doc_id: str):
        self.vectorstore.delete_chunks_by_doc(doc_id)
        with self.db.connect() as conn:
            conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
