# backend/main.py
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from backend.database import Database
from backend.config import Settings
from backend.services.embedder import Embedder
from backend.services.vectorstore import VectorStore
from backend.services.ingest import IngestService
from backend.services.llm import LLMService
from backend.routers.folders import make_folders_router
from backend.routers.tags import make_tags_router
from backend.routers.knowledge import make_knowledge_router
from backend.routers.search import make_search_router
from backend.routers.chat import make_chat_router


def create_app(db_path: str = "data/knowledge.db") -> FastAPI:
    app = FastAPI(title="KnowledgeAI")
    settings = Settings()
    db = Database(db_path)
    embedder = Embedder()
    vectorstore = VectorStore(db)
    llm = LLMService(settings)
    ingest = IngestService(db=db, embedder=embedder, vectorstore=vectorstore, settings=settings, llm_service=llm)

    app.include_router(make_folders_router(db))
    app.include_router(make_tags_router(db))
    app.include_router(make_knowledge_router(db, ingest))
    app.include_router(make_search_router(db, embedder, vectorstore))
    app.include_router(make_chat_router(db, embedder, vectorstore, llm))

    frontend_dist = Path("frontend/dist")
    if frontend_dist.exists():
        app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="static")

    return app


app = create_app()
