# backend/routers/tags.py
import uuid
from fastapi import APIRouter, HTTPException
from backend.database import Database
from backend.models import TagCreate, TagOut
from typing import List

def make_tags_router(db: Database) -> APIRouter:
    router = APIRouter(prefix="/api/tags", tags=["tags"])
    @router.post("", response_model=TagOut)
    def create_tag(body: TagCreate):
        with db.connect() as conn:
            existing = conn.execute("SELECT id FROM tags WHERE name = ?", (body.name,)).fetchone()
        if existing:
            return TagOut(id=existing["id"], name=body.name)
        tag_id = str(uuid.uuid4())
        with db.connect() as conn:
            conn.execute("INSERT INTO tags (id, name) VALUES (?, ?)", (tag_id, body.name))
        return TagOut(id=tag_id, name=body.name)

    @router.get("", response_model=List[TagOut])
    def list_tags():
        with db.connect() as conn:
            rows = conn.execute("SELECT id, name FROM tags ORDER BY name").fetchall()
        return [TagOut(id=row["id"], name=row["name"]) for row in rows]

    @router.delete("/{tag_id}")
    def delete_tag(tag_id: str):
        with db.connect() as conn:
            row = conn.execute("SELECT id FROM tags WHERE id = ?", (tag_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Tag not found")
            conn.execute("DELETE FROM tags WHERE id = ?", (tag_id,))
        return {"ok": True}

    return router
