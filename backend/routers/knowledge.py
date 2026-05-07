from fastapi import APIRouter, HTTPException
from typing import List, Optional
from pydantic import BaseModel
from collections import defaultdict
from backend.database import Database
from backend.services.ingest import IngestService
from backend.models import DocumentOut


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


def make_knowledge_router(db: Database, ingest: IngestService) -> APIRouter:
    router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])

    @router.post("/paste")
    def ingest_paste(body: PasteRequest):
        doc_id = ingest.ingest_text(body.title, body.content)
        return {"id": doc_id}

    @router.post("/file-path")
    def ingest_file_path(body: PathRequest):
        doc_id = ingest.ingest_file(body.path, body.title)
        if not doc_id:
            raise HTTPException(status_code=400, detail="File not found or unsupported format")
        return {"id": doc_id}

    @router.post("/folder-path")
    def ingest_folder_path(body: PathRequest):
        doc_ids = ingest.ingest_folder(body.path)
        return {"count": len(doc_ids), "ids": doc_ids}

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

    return router
