from fastapi import APIRouter
from typing import List, Optional
from backend.database import Database
from backend.services.embedder import Embedder
from backend.services.vectorstore import VectorStore
from backend.models import SearchRequest, SearchResult

def make_search_router(db: Database, embedder: Embedder, vectorstore: VectorStore) -> APIRouter:
    router = APIRouter(prefix="/api/search", tags=["search"])
    @router.post("", response_model=List[SearchResult])
    def semantic_search(body: SearchRequest):
        query_vec = embedder.embed(body.query)
        doc_ids = None
        if body.folder_id:
            with db.connect() as conn:
                rows = conn.execute(
                    "SELECT doc_id FROM document_folders WHERE folder_id = ?",
                    (body.folder_id,)
                ).fetchall()
            doc_ids = [r["doc_id"] for r in rows]
        chunks = vectorstore.search(query_vec, top_k=body.top_k, doc_ids=doc_ids)
        results = []
        for chunk in chunks:
            with db.connect() as conn:
                doc = conn.execute(
                    "SELECT title, source_path FROM documents WHERE id = ?",
                    (chunk["doc_id"],)
                ).fetchone()
            if doc:
                results.append(SearchResult(
                    doc_id=chunk["doc_id"],
                    doc_title=doc["title"],
                    chunk_content=chunk["content"],
                    score=chunk["score"],
                    source_path=doc["source_path"],
                ))
        return results

    return router
