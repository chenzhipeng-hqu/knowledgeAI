# backend/main.py
import logging
import webbrowser
import threading
import uvicorn
from contextlib import asynccontextmanager
from fastapi import FastAPI

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("knowledgeai")
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path

from backend.config import Settings
from backend.database import Database
from backend.services.embedder import Embedder
from backend.services.vectorstore import VectorStore
from backend.services.ingest import IngestService
from backend.services.llm import LLMService
from backend.services.file_watcher import FileWatcher
from backend.routers.folders import make_folders_router
from backend.routers.tags import make_tags_router
from backend.routers.knowledge import make_knowledge_router
from backend.routers.search import make_search_router
from backend.routers.chat import make_chat_router
from backend.routers.settings import make_settings_router
from backend.routers.browse import make_browse_router
from backend.routers.llm import make_llm_router


def create_app(db_path: str = "data/knowledge.db", config_path: str = "config.ini") -> FastAPI:
    logger.info("正在初始化应用，db=%s config=%s", db_path, config_path)
    settings = Settings(config_path)
    logger.info("LLM 模式: %s", settings.llm_mode)
    db = Database(db_path)
    logger.info("数据库已连接: %s", db_path)
    embedder = Embedder()
    logger.info("Embedder 已加载")
    vectorstore = VectorStore(db)
    llm = LLMService(settings)
    ingest = IngestService(db=db, embedder=embedder, vectorstore=vectorstore, settings=settings, llm_service=llm)

    # Check vision support at startup
    vision = llm.check_vision_support()
    logger.info("视觉模型支持: %s", vision)

    watcher = None
    if settings.watcher_mode == "auto":
        watcher = FileWatcher(ingest)
        logger.info("文件监听已启用，间隔: %ss", settings.watcher_interval)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if watcher:
            watcher.start()
        yield
        if watcher:
            watcher.stop()

    app = FastAPI(title="KnowledgeAI", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost", "http://localhost:8000", "http://127.0.0.1:8000", "http://localhost:5173"],
        allow_origin_regex=r"chrome-extension://.*",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(make_folders_router(db))
    app.include_router(make_tags_router(db))
    app.include_router(make_knowledge_router(db, ingest, llm))
    app.include_router(make_search_router(db, embedder, vectorstore))
    app.include_router(make_chat_router(db, embedder, vectorstore, llm))
    app.include_router(make_settings_router())
    app.include_router(make_browse_router())
    app.include_router(make_llm_router())

    frontend_dist = Path("frontend/dist")
    if frontend_dist.exists():
        app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="static")

    return app


app = create_app()


if __name__ == "__main__":
    def open_browser():
        import time
        time.sleep(1.5)
        webbrowser.open("http://localhost:8000")

    threading.Thread(target=open_browser, daemon=True).start()
    uvicorn.run(app, host="0.0.0.0", port=8000)
