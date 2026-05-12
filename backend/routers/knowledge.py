import uuid as _uuid
import shutil
import tempfile
import json
from pathlib import Path
from fastapi import APIRouter, HTTPException, UploadFile, File
from fastapi.responses import StreamingResponse
from typing import List, Optional
from pydantic import BaseModel
from collections import defaultdict
from backend.database import Database
from backend.services.ingest import IngestService
from backend.services.llm import LLMService
from backend.models import DocumentOut, MetaUpdate


class PasteRequest(BaseModel):
    title: str
    content: str


class WebRequest(BaseModel):
    title: str
    content: str
    folder_id: Optional[str] = None


class PathRequest(BaseModel):
    path: str
    title: Optional[str] = None
    recursive: bool = False


def make_knowledge_router(db: Database, ingest: IngestService, llm: LLMService) -> APIRouter:
    router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])

    def llm_suggest(doc_id: str) -> tuple[list[str], list[str]]:
        with db.connect() as conn:
            rows = conn.execute(
                "SELECT content FROM chunks WHERE doc_id = ? ORDER BY rowid LIMIT 20",
                (doc_id,)
            ).fetchall()
        content = " ".join(r["content"] for r in rows)[:3000]
        tags = llm.generate_tags(content)
        folders = llm.generate_folders(content)
        return tags, folders

    @router.post("/paste")
    def ingest_paste(body: PasteRequest):
        try:
            doc_id = ingest.ingest_text(body.title, body.content)
        except ValueError as e:
            raise HTTPException(status_code=409, detail=str(e))
        return {"id": doc_id}

    @router.post("/file-path")
    def ingest_file_path(body: PathRequest):
        try:
            doc_id = ingest.ingest_file(body.path, body.title)
        except ValueError as e:
            raise HTTPException(status_code=409, detail=str(e))
        if not doc_id:
            raise HTTPException(status_code=400, detail="File not found or unsupported format")
        return {"id": doc_id}

    @router.post("/upload")
    def ingest_upload(file: UploadFile = File(...)):
        filename = file.filename or "upload"
        suffix = Path(filename).suffix.lower()
        from backend.services.ingest import SUPPORTED_EXTENSIONS
        if suffix not in SUPPORTED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"不支持的文件格式 {suffix}，支持：{', '.join(sorted(SUPPORTED_EXTENSIONS))}"
            )
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            shutil.copyfileobj(file.file, tmp)
            tmp_path = tmp.name
        try:
            doc_id = ingest.ingest_file(tmp_path, file.filename)
        except ValueError as e:
            Path(tmp_path).unlink(missing_ok=True)
            raise HTTPException(status_code=409, detail=str(e))
        Path(tmp_path).unlink(missing_ok=True)
        if not doc_id:
            raise HTTPException(status_code=400, detail="文件解析结果为空，请确认文件内容是否可读")
        return {"id": doc_id}

    @router.post("/folder-path")
    def ingest_folder_path(body: PathRequest):
        doc_ids = ingest.ingest_folder(body.path, recursive=body.recursive)
        return {"count": len(doc_ids), "ids": doc_ids}

    @router.post("/folder-path/stream")
    def ingest_folder_stream(body: PathRequest):
        """SSE 流式接口：并行解析 + 跨文件合并 embedding"""
        import json as _json

        def generate():
            for evt in ingest.ingest_folder_parallel(body.path, recursive=body.recursive):
                yield f"data: {_json.dumps(evt)}\n\n"

        return StreamingResponse(generate(), media_type="text/event-stream")

    @router.post("/web")
    def ingest_web(body: WebRequest):
        doc_id = ingest.ingest_text(body.title, body.content)
        if body.folder_id:
            with db.connect() as conn:
                conn.execute(
                    "INSERT OR IGNORE INTO document_folders (doc_id, folder_id) VALUES (?, ?)",
                    (doc_id, body.folder_id)
                )
        return {"id": doc_id}

    @router.get("", response_model=List[DocumentOut])
    def list_documents(folder_id: Optional[str] = None):
        with db.connect() as conn:
            if folder_id:
                rows = conn.execute(
                    """SELECT d.id, d.title, d.source_path, d.file_hash
                       FROM documents d
                       JOIN document_folders df ON d.id = df.doc_id
                       WHERE df.folder_id = ?""",
                    (folder_id,)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT id, title, source_path, file_hash FROM documents"
                ).fetchall()

            if not rows:
                return []

            doc_ids = [r["id"] for r in rows]
            placeholders = ",".join("?" * len(doc_ids))

            tag_rows = conn.execute(
                f"SELECT dt.doc_id, t.name FROM tags t JOIN document_tags dt ON t.id = dt.tag_id WHERE dt.doc_id IN ({placeholders})",
                doc_ids
            ).fetchall()
            folder_rows = conn.execute(
                f"SELECT df.doc_id, f.name FROM folders f JOIN document_folders df ON f.id = df.folder_id WHERE df.doc_id IN ({placeholders})",
                doc_ids
            ).fetchall()

        tags_by_doc = defaultdict(list)
        for r in tag_rows:
            tags_by_doc[r["doc_id"]].append(r["name"])

        folders_by_doc = defaultdict(list)
        for r in folder_rows:
            folders_by_doc[r["doc_id"]].append(r["name"])

        return [
            DocumentOut(
                id=row["id"],
                title=row["title"],
                source_path=row["source_path"],
                file_hash=row["file_hash"],
                tags=tags_by_doc[row["id"]],
                folders=folders_by_doc[row["id"]],
            )
            for row in rows
        ]

    @router.delete("/{doc_id}")
    def delete_document(doc_id: str):
        ingest.delete_document(doc_id)
        return {"ok": True}

    @router.post("/{doc_id}/folders/{folder_id}")
    def add_to_folder(doc_id: str, folder_id: str):
        with db.connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO document_folders (doc_id, folder_id) VALUES (?, ?)",
                (doc_id, folder_id)
            )
        return {"ok": True}

    @router.delete("/{doc_id}/folders/{folder_id}")
    def remove_from_folder(doc_id: str, folder_id: str):
        with db.connect() as conn:
            conn.execute(
                "DELETE FROM document_folders WHERE doc_id = ? AND folder_id = ?",
                (doc_id, folder_id)
            )
        return {"ok": True}

    @router.post("/{doc_id}/suggest")
    def suggest_meta(doc_id: str):
        with db.connect() as conn:
            row = conn.execute("SELECT id FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Document not found")
        try:
            tags, folders = llm_suggest(doc_id)
        except Exception:
            tags, folders = [], []
        return {"tags": tags, "folders": folders}

    @router.post("/{doc_id}/meta")
    def update_meta(doc_id: str, body: MetaUpdate):
        with db.connect() as conn:
            row = conn.execute("SELECT id FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Document not found")

        with db.connect() as conn:
            for name in body.add_tags:
                existing = conn.execute("SELECT id FROM tags WHERE name = ?", (name,)).fetchone()
                tag_id = existing["id"] if existing else str(_uuid.uuid4())
                if not existing:
                    conn.execute("INSERT INTO tags (id, name) VALUES (?, ?)", (tag_id, name))
                conn.execute(
                    "INSERT OR IGNORE INTO document_tags (doc_id, tag_id) VALUES (?, ?)",
                    (doc_id, tag_id)
                )
            for name in body.remove_tags:
                existing = conn.execute("SELECT id FROM tags WHERE name = ?", (name,)).fetchone()
                if existing:
                    conn.execute(
                        "DELETE FROM document_tags WHERE doc_id = ? AND tag_id = ?",
                        (doc_id, existing["id"])
                    )
            for name in body.add_folders:
                existing = conn.execute("SELECT id FROM folders WHERE name = ?", (name,)).fetchone()
                folder_id = existing["id"] if existing else str(_uuid.uuid4())
                if not existing:
                    conn.execute(
                        "INSERT INTO folders (id, name, parent_id) VALUES (?, ?, NULL)",
                        (folder_id, name)
                    )
                conn.execute(
                    "INSERT OR IGNORE INTO document_folders (doc_id, folder_id) VALUES (?, ?)",
                    (doc_id, folder_id)
                )
            for name in body.remove_folders:
                existing = conn.execute("SELECT id FROM folders WHERE name = ?", (name,)).fetchone()
                if existing:
                    conn.execute(
                        "DELETE FROM document_folders WHERE doc_id = ? AND folder_id = ?",
                        (doc_id, existing["id"])
                    )
        return {"ok": True}

    return router
