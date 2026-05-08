from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from typing import List
from backend.database import Database
from backend.services.embedder import Embedder
from backend.services.vectorstore import VectorStore
from backend.services.llm import LLMService
from backend.models import ChatRequest, SearchResult

def make_chat_router(db: Database, embedder: Embedder, vectorstore: VectorStore, llm: LLMService) -> APIRouter:
    router = APIRouter(prefix="/api/chat", tags=["chat"])
    @router.post("/sources", response_model=List[SearchResult])
    def get_sources(body: ChatRequest):
        query_vec = embedder.embed(body.message)
        doc_ids = None
        if body.folder_id:
            with db.connect() as conn:
                rows = conn.execute(
                    "SELECT doc_id FROM document_folders WHERE folder_id = ?",
                    (body.folder_id,)
                ).fetchall()
            doc_ids = [r["doc_id"] for r in rows]
        chunks = vectorstore.search(query_vec, top_k=5, doc_ids=doc_ids)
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

    @router.post("")
    def chat(body: ChatRequest):
        query_vec = embedder.embed(body.message)
        doc_ids = None
        if body.folder_id:
            with db.connect() as conn:
                rows = conn.execute(
                    "SELECT doc_id FROM document_folders WHERE folder_id = ?",
                    (body.folder_id,)
                ).fetchall()
            doc_ids = [r["doc_id"] for r in rows]
        chunks = vectorstore.search(query_vec, top_k=5, doc_ids=doc_ids)
        context = []
        for c in chunks:
            with db.connect() as conn:
                doc = conn.execute(
                    "SELECT title FROM documents WHERE id = ?", (c["doc_id"],)
                ).fetchone()
            title = doc["title"] if doc else "未知文档"
            context.append({"title": title, "content": c["content"]})
        system_prompt = llm.build_rag_prompt(body.message, context)

        messages = [{"role": "system", "content": system_prompt}]
        for msg in body.history:
            messages.append({"role": msg.role, "content": msg.content})
        messages.append({"role": "user", "content": body.message})

        def generate():
            try:
                for text in llm.chat_stream(messages):
                    yield text
            except Exception as e:
                yield f"\n[错误：{str(e)}]"

        return StreamingResponse(generate(), media_type="text/plain")

    return router
