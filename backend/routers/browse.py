# backend/routers/browse.py
import asyncio
from fastapi import APIRouter, HTTPException

SUPPORTED_FILETYPES = [
    (
        "支持的文件",
        "*.pdf *.docx *.doc *.xlsx *.xls *.csv *.md *.txt *.html *.htm "
        "*.jpg *.jpeg *.png *.webp *.bmp *.tiff"
    ),
    ("所有文件", "*.*"),
]


def _open_file_dialog() -> str:
    import tkinter as tk
    from tkinter import filedialog
    root = tk.Tk()
    root.withdraw()
    root.wm_attributes("-topmost", True)
    try:
        path = filedialog.askopenfilename(filetypes=SUPPORTED_FILETYPES)
        return path or ""
    finally:
        root.destroy()


def _open_folder_dialog() -> str:
    import tkinter as tk
    from tkinter import filedialog
    root = tk.Tk()
    root.withdraw()
    root.wm_attributes("-topmost", True)
    try:
        path = filedialog.askdirectory()
        return path or ""
    finally:
        root.destroy()


def make_browse_router() -> APIRouter:
    router = APIRouter(prefix="/api/browse", tags=["browse"])

    @router.post("/file")
    async def browse_file():
        try:
            path = await asyncio.wait_for(
                asyncio.to_thread(_open_file_dialog),
                timeout=30.0
            )
            return {"path": path}
        except asyncio.TimeoutError:
            raise HTTPException(status_code=504, detail="选择超时，请重试")
        except Exception:
            raise HTTPException(status_code=503, detail="GUI 不可用，请手动输入路径")

    @router.post("/folder")
    async def browse_folder():
        try:
            path = await asyncio.wait_for(
                asyncio.to_thread(_open_folder_dialog),
                timeout=30.0
            )
            return {"path": path}
        except asyncio.TimeoutError:
            raise HTTPException(status_code=504, detail="选择超时，请重试")
        except Exception:
            raise HTTPException(status_code=503, detail="GUI 不可用，请手动输入路径")

    return router
