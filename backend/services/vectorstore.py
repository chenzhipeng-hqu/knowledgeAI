# backend/services/vectorstore.py
import math
import sqlite3
import struct
import uuid
from typing import List, Dict, Any
from backend.database import Database


def _encode_vector(vector: List[float]) -> bytes:
    return struct.pack(f"{len(vector)}f", *vector)


def _decode_vector(blob: bytes) -> List[float]:
    num_floats = len(blob) // 4
    return list(struct.unpack(f"{num_floats}f", blob))


def _cosine_distance(v1: List[float], v2: List[float]) -> float:
    """Calculate cosine distance between two vectors."""
    dot_product = sum(a * b for a, b in zip(v1, v2))
    norm1 = math.sqrt(sum(a * a for a in v1))
    norm2 = math.sqrt(sum(b * b for b in v2))
    if norm1 == 0 or norm2 == 0:
        return 1.0
    return 1.0 - (dot_product / (norm1 * norm2))


class VectorStore:
    def __init__(self, db: Database):
        self.db = db

    def add_chunk(self, chunk_id: str, doc_id: str, content: str, embedding: List[float]):
        blob = _encode_vector(embedding)
        with self.db.connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO chunks (id, doc_id, content, embedding) VALUES (?, ?, ?, ?)",
                (chunk_id, doc_id, content, blob)
            )

    def search(self, query_vector: List[float], top_k: int = 5, doc_ids: List[str] = None) -> List[Dict[str, Any]]:
        blob = _encode_vector(query_vector)

        try:
            return self._search_with_extension(blob, query_vector, top_k, doc_ids)
        except sqlite3.OperationalError:
            # Fallback: sqlite-vec extension not available, use Python implementation
            return self._search_python(query_vector, top_k, doc_ids)

    def _search_with_extension(self, blob: bytes, query_vector: List[float], top_k: int, doc_ids: List[str]) -> List[Dict[str, Any]]:
        import sqlite3
        with self.db.connect() as conn:
            if doc_ids:
                placeholders = ",".join("?" * len(doc_ids))
                sql = f"""
                    SELECT c.id as chunk_id, c.doc_id, c.content,
                           vec_distance_cosine(c.embedding, ?) as distance
                    FROM chunks c
                    WHERE c.doc_id IN ({placeholders})
                    ORDER BY distance ASC
                    LIMIT ?
                """
                rows = conn.execute(sql, [blob] + doc_ids + [top_k]).fetchall()
            else:
                sql = """
                    SELECT c.id as chunk_id, c.doc_id, c.content,
                           vec_distance_cosine(c.embedding, ?) as distance
                    FROM chunks c
                    ORDER BY distance ASC
                    LIMIT ?
                """
                rows = conn.execute(sql, [blob, top_k]).fetchall()
            return [
                {
                    "chunk_id": row["chunk_id"],
                    "doc_id": row["doc_id"],
                    "content": row["content"],
                    "score": 1.0 - row["distance"],
                }
                for row in rows
            ]

    def _search_python(self, query_vector: List[float], top_k: int, doc_ids: List[str] = None) -> List[Dict[str, Any]]:
        with self.db.connect() as conn:
            where_clause = ""
            params = []
            if doc_ids:
                placeholders = ",".join("?" * len(doc_ids))
                where_clause = f"WHERE doc_id IN ({placeholders})"
                params = doc_ids

            all_chunks = conn.execute(
                f"SELECT id as chunk_id, doc_id, content, embedding FROM chunks {where_clause}",
                params
            ).fetchall()

            scored = []
            for chunk in all_chunks:
                if chunk["embedding"]:
                    stored_vec = _decode_vector(chunk["embedding"])
                    distance = _cosine_distance(query_vector, stored_vec)
                    scored.append({
                        "chunk_id": chunk["chunk_id"],
                        "doc_id": chunk["doc_id"],
                        "content": chunk["content"],
                        "score": 1.0 - distance,
                    })

            scored.sort(key=lambda x: x["score"], reverse=True)
            return scored[:top_k]

    def delete_chunks_by_doc(self, doc_id: str):
        with self.db.connect() as conn:
            conn.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))
