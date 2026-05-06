import threading
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler


SUPPORTED = {".txt", ".md", ".pdf", ".docx", ".doc", ".xlsx", ".xls",
             ".csv", ".html", ".htm", ".jpg", ".jpeg", ".png", ".webp"}


class _KnowledgeHandler(FileSystemEventHandler):
    def __init__(self, ingest_service):
        self.ingest = ingest_service

    def on_created(self, event):
        if not event.is_directory and Path(event.src_path).suffix.lower() in SUPPORTED:
            self.ingest.ingest_file(event.src_path)

    def on_modified(self, event):
        if not event.is_directory and Path(event.src_path).suffix.lower() in SUPPORTED:
            self.ingest.ingest_file(event.src_path)

    def on_deleted(self, event):
        if not event.is_directory:
            from backend.database import db
            with db.connect() as conn:
                row = conn.execute(
                    "SELECT id FROM documents WHERE source_path = ?", (event.src_path,)
                ).fetchone()
                if row:
                    self.ingest.delete_document(row["id"])


class FileWatcher:
    def __init__(self, ingest_service):
        self.ingest = ingest_service
        self._observer = Observer()
        self._watched_paths = set()

    def watch(self, folder_path: str):
        if folder_path in self._watched_paths:
            return
        handler = _KnowledgeHandler(self.ingest)
        self._observer.schedule(handler, folder_path, recursive=True)
        self._watched_paths.add(folder_path)

    def start(self):
        if not self._observer.is_alive():
            self._observer.start()

    def stop(self):
        self._observer.stop()
        self._observer.join()
