# backend/routers/folders.py
import uuid
from fastapi import APIRouter, HTTPException
from backend.database import Database
from backend.models import FolderCreate, FolderOut
from typing import List

def get_folder_tree(db: Database) -> List[FolderOut]:
    with db.connect() as conn:
        rows = conn.execute("SELECT id, name, parent_id FROM folders").fetchall()
    folders = {row["id"]: FolderOut(id=row["id"], name=row["name"], parent_id=row["parent_id"]) for row in rows}
    roots = []
    for f in folders.values():
        if f.parent_id and f.parent_id in folders:
            folders[f.parent_id].children.append(f)
        else:
            roots.append(f)
    return roots


def make_folders_router(db: Database) -> APIRouter:
    router = APIRouter(prefix="/api/folders", tags=["folders"])
    @router.post("", response_model=FolderOut)
    def create_folder(body: FolderCreate):
        folder_id = str(uuid.uuid4())
        with db.connect() as conn:
            conn.execute(
                "INSERT INTO folders (id, name, parent_id) VALUES (?, ?, ?)",
                (folder_id, body.name, body.parent_id)
            )
        return FolderOut(id=folder_id, name=body.name, parent_id=body.parent_id)

    @router.get("", response_model=List[FolderOut])
    def list_folders():
        return get_folder_tree(db)

    @router.delete("/{folder_id}")
    def delete_folder(folder_id: str):
        with db.connect() as conn:
            row = conn.execute("SELECT id FROM folders WHERE id = ?", (folder_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Folder not found")
            conn.execute("DELETE FROM folders WHERE id = ?", (folder_id,))
        return {"ok": True}

    return router
