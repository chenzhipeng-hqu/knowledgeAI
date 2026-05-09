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
import os as _os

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


def _add_cors(app: FastAPI) -> None:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost", "http://localhost:8000", "http://127.0.0.1:8000", "http://localhost:5173"],
        allow_origin_regex=r"chrome-extension://.*",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


def create_app(db_path: str = "data/knowledge.db", config_path: str = "config.ini") -> FastAPI:
    from backend.services.embedder import check_model_ready
    from backend.routers.model import make_model_router

    model_dir = str(Path(__file__).parent.parent / "data" / "models")
    model_ok = check_model_ready(model_dir)

    if not model_ok:
        logger.warning("嵌入模型未就绪，进入 Phase-1（仅模型下载模式）")
        app = FastAPI(title="KnowledgeAI - 模型安装")
        _add_cors(app)
        app.include_router(make_model_router(model_ready=False, model_dir=model_dir))
        frontend_dist = Path("frontend/dist")
        if frontend_dist.exists():
            app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="static")
        return app

    # Phase 2: 正常完整启动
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

    vision = llm.check_vision_support()
    logger.info("视觉模型支持: %s", vision)

    watcher = None
    if settings.watcher_mode == "auto":
        watcher = FileWatcher(ingest)
        logger.info("文件监听已启用，间隔: %ss", settings.watcher_interval)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if watcher:
            watcher.start()
        yield
        if watcher:
            watcher.stop()

    app = FastAPI(title="KnowledgeAI", lifespan=lifespan)
    _add_cors(app)

    app.include_router(make_model_router(model_ready=True, model_dir=model_dir))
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


if _os.environ.get("KNOWLEDGEAI_CHILD") == "1" or __name__ != "__main__":
    app = create_app()


if __name__ == "__main__":
    import argparse
    import subprocess
    import sys as _sys

    parser = argparse.ArgumentParser()
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--no-browser", action="store_true")
    args, _ = parser.parse_known_args()

    if args.child:
        # 确保端口未被占用，若有旧进程则终止
        import signal as _signal
        try:
            import socket as _socket
            s = _socket.socket()
            s.setsockopt(_socket.SOL_SOCKET, _socket.SO_REUSEADDR, 1)
            s.bind(("0.0.0.0", 8000))
            s.close()
        except OSError:
            # 端口被占用，找到并终止占用进程
            import subprocess as _sp
            result = _sp.run(["lsof", "-ti:8000"], capture_output=True, text=True)
            pids = result.stdout.strip().split()
            for pid in pids:
                try:
                    _os.kill(int(pid), _signal.SIGTERM)
                    logger.info("终止旧进程 PID=%s", pid)
                except Exception:
                    pass
            import time as _time
            _time.sleep(1)

        if not args.no_browser:
            def open_browser():
                import time
                time.sleep(1.5)
                webbrowser.open("http://localhost:8000")
            threading.Thread(target=open_browser, daemon=True).start()

        uvicorn.run(app, host="0.0.0.0", port=8000)
    else:
        def _kill_child(proc: "subprocess.Popen[bytes]") -> None:
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

        first_run = True
        child_proc = None
        while True:
            extra = ["--child"] if first_run else ["--child", "--no-browser"]
            child_proc = subprocess.Popen(
                [_sys.executable, "-m", "backend.main"] + extra + _sys.argv[1:],
                env={**_os.environ, "KNOWLEDGEAI_CHILD": "1"},
            )
            try:
                returncode = child_proc.wait()
            except KeyboardInterrupt:
                _kill_child(child_proc)
                break
            first_run = False
            if returncode != 42:
                break
            logger.info("检测到退出码 42，重启子进程...")
