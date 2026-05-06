# backend/main.py
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from backend.database import Database
from backend.routers.folders import make_folders_router
from backend.routers.tags import make_tags_router


def create_app(db_path: str = "data/knowledge.db") -> FastAPI:
    app = FastAPI(title="KnowledgeAI")
    db = Database(db_path)

    app.include_router(make_folders_router(db))
    app.include_router(make_tags_router(db))

    frontend_dist = Path("frontend/dist")
    if frontend_dist.exists():
        app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="static")

    return app


app = create_app()
