# backend/routers/model.py
import json
import logging
import os
import threading
import time
from fastapi import APIRouter
from fastapi.responses import StreamingResponse

logger = logging.getLogger("knowledgeai.model")

# 全局下载状态（单进程内共享）
_download_state: dict = {
    "running": False,
    "current_file": "",
    "downloaded_mb": 0.0,
    "total_mb": 0.0,
    "percent": 0,
    "status": "idle",   # idle | downloading | done | error | cancelled
    "error": None,
}
_state_lock = threading.Lock()
_cancel_event = threading.Event()


def _update_state(patch: dict):
    with _state_lock:
        _download_state.update(patch)


def _do_download(model_dir: str):
    """在后台线程中执行模型下载。"""
    from huggingface_hub import snapshot_download
    from tqdm import tqdm

    _cancel_event.clear()
    _update_state({"status": "downloading", "running": True, "error": None, "percent": 0})

    class _ProgressTqdm(tqdm):
        def update(self, n=1):
            super().update(n)
            if _cancel_event.is_set():
                raise InterruptedError("用户取消下载")
            if self.total:
                pct = int(self.n * 100 / self.total)
                mb_done = self.n / 1024 / 1024
                mb_total = self.total / 1024 / 1024
                desc = self.desc or ""
                _update_state({
                    "current_file": desc,
                    "downloaded_mb": round(mb_done, 1),
                    "total_mb": round(mb_total, 1),
                    "percent": pct,
                })
                print(f"\r  [{pct:3d}%] {desc}  {mb_done:.1f}/{mb_total:.1f} MB", end="", flush=True)

    try:
        snapshot_download(
            repo_id="BAAI/bge-m3",
            cache_dir=model_dir,
            ignore_patterns=["*.msgpack", "flax_model*", "tf_model*", "rust_model*"],
            tqdm_class=_ProgressTqdm,
        )
        print()
        _update_state({"status": "done", "running": False, "percent": 100})
        logger.info("模型下载完成，延迟 1 秒后以退出码 42 退出")
        time.sleep(1)
        os._exit(42)

    except InterruptedError:
        logger.info("模型下载已被用户取消")
        _update_state({"status": "cancelled", "running": False})
    except Exception as e:
        logger.error("模型下载失败: %s", e)
        _update_state({"status": "error", "running": False, "error": str(e)})


def make_model_router(model_ready: bool = False, model_dir: str = "data/models") -> APIRouter:
    """
    工厂函数。
    model_ready: 由 create_app 在启动时检测后传入。
    """
    router = APIRouter(prefix="/api/model", tags=["model"])

    @router.get("/status")
    def model_status():
        with _state_lock:
            downloading = _download_state["running"]
        return {
            "ready": model_ready,
            "downloading": downloading,
            "model": "BAAI/bge-m3",
            "path": model_dir,
        }

    @router.post("/download")
    def start_download():
        if model_ready:
            from fastapi import HTTPException
            raise HTTPException(status_code=409, detail="Model is already installed")
        with _state_lock:
            if _download_state["running"]:
                return {"started": False, "reason": "already_running"}
            _download_state["running"] = True  # claim the slot atomically
        t = threading.Thread(target=_do_download, args=(model_dir,), daemon=True)
        t.start()
        return {"started": True}

    @router.post("/cancel")
    def cancel_download():
        with _state_lock:
            running = _download_state["running"]
        if not running:
            return {"cancelled": False, "reason": "not_running"}
        _cancel_event.set()
        return {"cancelled": True}

    @router.get("/progress")
    def download_progress():
        def event_stream():
            while True:
                with _state_lock:
                    state = dict(_download_state)
                payload = json.dumps({
                    "status": state["status"],
                    "file": state["current_file"],
                    "downloaded_mb": state["downloaded_mb"],
                    "total_mb": state["total_mb"],
                    "percent": state["percent"],
                    **({"message": state["error"]} if state["error"] else {}),
                })
                yield f"data: {payload}\n\n"
                if state["status"] in ("done", "error", "cancelled"):
                    break
                time.sleep(0.5)

        return StreamingResponse(event_stream(), media_type="text/event-stream")

    return router
