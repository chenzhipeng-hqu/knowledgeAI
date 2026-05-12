# Folder Ingest Parallel Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Speed up batch folder ingestion by parsing files in parallel (ThreadPoolExecutor) and merging all chunks into a single `embed_batch` call.

**Architecture:** `ingest_folder_parallel()` is a generator on `IngestService` that yields SSE event dicts through 4 phases: parallel parse → serial DB insert → cross-file batch embed → chunk write. The existing `/folder-path/stream` endpoint replaces its inline logic with a call to this generator. Frontend handles a new `embedding` event type.

**Tech Stack:** Python `concurrent.futures.ThreadPoolExecutor`, FastAPI `StreamingResponse`, Vue 3 `ref`/`computed`.

---

## File Map

| File | Change |
|------|--------|
| `backend/services/ingest.py` | Add `ingest_folder_parallel()` generator method |
| `backend/routers/knowledge.py` | Replace inline logic in `/folder-path/stream` with call to `ingest_folder_parallel()` |
| `frontend/src/components/IngestModal.vue` | Handle `embedding` SSE event type in `submitFolder` |
| `tests/test_routers_knowledge.py` | Add tests for `ingest_folder_parallel` and stream endpoint |

---

### Task 1: Add `ingest_folder_parallel` to IngestService

**Files:**
- Modify: `backend/services/ingest.py`
- Test: `tests/test_routers_knowledge.py`

- [ ] **Step 1: Write the failing tests**

Add to `tests/test_routers_knowledge.py`:

```python
import tempfile
from unittest.mock import MagicMock, patch
from backend.services.ingest import IngestService
from backend.database import Database
from backend.services.vectorstore import VectorStore


def _make_ingest_svc(tmp_path):
    """Helper: IngestService with mocked embedder and real DB."""
    db = Database(str(tmp_path / "k.db"))
    vs = VectorStore(db)
    embedder = MagicMock()
    embedder.embed_batch.side_effect = lambda texts: [[0.1] * 10] * len(texts)
    settings = MagicMock()
    settings.chunk_size = 512
    settings.chunk_overlap = 64
    return IngestService(db=db, embedder=embedder, vectorstore=vs, settings=settings)


def test_ingest_folder_parallel_basic(tmp_path):
    (tmp_path / "a.txt").write_text("word " * 100)
    (tmp_path / "b.txt").write_text("other " * 100)
    svc = _make_ingest_svc(tmp_path)

    events = list(svc.ingest_folder_parallel(str(tmp_path)))
    types = [e["type"] for e in events]

    assert events[0]["type"] == "scan"
    assert events[0]["total"] == 2
    assert types.count("start") == 2
    assert types.count("done") == 2
    assert "embedding" in types
    assert types[-1] == "finish"
    assert events[-1]["count"] == 2
    assert events[-1]["skipped"] == 0


def test_ingest_folder_parallel_skip_duplicate(tmp_path):
    (tmp_path / "dup.txt").write_text("word " * 100)
    svc = _make_ingest_svc(tmp_path)

    # First ingest
    list(svc.ingest_folder_parallel(str(tmp_path)))
    # Second ingest of same folder
    events = list(svc.ingest_folder_parallel(str(tmp_path)))
    types = [e["type"] for e in events]

    assert "skip" in types
    skip_evt = next(e for e in events if e["type"] == "skip")
    assert skip_evt["reason"] == "已存在"
    assert events[-1]["skipped"] == 1
    assert events[-1]["count"] == 0


def test_ingest_folder_parallel_empty_dir(tmp_path):
    svc = _make_ingest_svc(tmp_path)
    events = list(svc.ingest_folder_parallel(str(tmp_path)))
    assert events[0]["type"] == "scan"
    assert events[0]["total"] == 0
    assert events[-1]["type"] == "finish"
    assert events[-1]["count"] == 0


def test_ingest_folder_parallel_missing_dir(tmp_path):
    svc = _make_ingest_svc(tmp_path)
    events = list(svc.ingest_folder_parallel(str(tmp_path / "nonexistent")))
    assert events[0]["type"] == "error"
    assert "不存在" in events[0]["reason"]


def test_ingest_folder_parallel_embed_failure_rollback(tmp_path):
    (tmp_path / "c.txt").write_text("word " * 100)
    db = Database(str(tmp_path / "k.db"))
    vs = VectorStore(db)
    embedder = MagicMock()
    embedder.embed_batch.side_effect = RuntimeError("GPU OOM")
    settings = MagicMock()
    settings.chunk_size = 512
    settings.chunk_overlap = 64
    svc = IngestService(db=db, embedder=embedder, vectorstore=vs, settings=settings)

    events = list(svc.ingest_folder_parallel(str(tmp_path)))
    types = [e["type"] for e in events]
    assert "error" in types
    # Verify document was rolled back from DB
    with db.connect() as conn:
        rows = conn.execute("SELECT id FROM documents").fetchall()
    assert len(rows) == 0
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
python3 -m pytest tests/test_routers_knowledge.py::test_ingest_folder_parallel_basic tests/test_routers_knowledge.py::test_ingest_folder_parallel_skip_duplicate tests/test_routers_knowledge.py::test_ingest_folder_parallel_empty_dir tests/test_routers_knowledge.py::test_ingest_folder_parallel_missing_dir tests/test_routers_knowledge.py::test_ingest_folder_parallel_embed_failure_rollback -v
```

Expected: all 5 FAIL with `AttributeError: 'IngestService' object has no attribute 'ingest_folder_parallel'`

- [ ] **Step 3: Implement `ingest_folder_parallel`**

Replace the top of `backend/services/ingest.py` imports section (add two imports):

```python
import logging
import uuid
import hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Generator, List, Optional
from backend.database import Database
from backend.services.embedder import Embedder
from backend.services.vectorstore import VectorStore
from backend.config import Settings
from backend.services.parsers import parse_file
```

Add the following method to `IngestService` after `ingest_folder` (before `delete_document`):

```python
    def ingest_folder_parallel(
        self, path: str, recursive: bool = False, workers: int = 4
    ) -> Generator[dict, None, None]:
        """并行解析 + 跨文件合并 embedding 的文件夹入库。Yields SSE event dicts."""
        folder = Path(path)
        if not folder.is_dir():
            yield {"type": "error", "reason": f"文件夹不存在: {path}"}
            return

        iterator = folder.rglob("*") if recursive else folder.glob("*")
        files = sorted(
            [f for f in iterator if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS]
        )
        total = len(files)
        file_index = {fpath: i + 1 for i, fpath in enumerate(files)}

        yield {"type": "scan", "total": total, "path": path}

        if total == 0:
            yield {"type": "finish", "count": 0, "skipped": 0, "total": 0}
            return

        # Phase 1: emit all start events, then parse in parallel
        for i, fpath in enumerate(files):
            yield {"type": "start", "file": fpath.name, "index": i + 1, "total": total}

        def _parse_one(fpath: Path):
            content = parse_file(str(fpath), self.llm_service)
            return fpath, content

        parse_results: dict[Path, tuple[str, str]] = {}  # fpath -> (content, file_hash)

        with ThreadPoolExecutor(max_workers=workers) as executor:
            future_to_fpath = {executor.submit(_parse_one, fpath): fpath for fpath in files}
            for fut in as_completed(future_to_fpath):
                fpath = future_to_fpath[fut]
                idx = file_index[fpath]
                try:
                    _, content = fut.result()
                    if not content.strip():
                        yield {"type": "skip", "file": fpath.name, "index": idx,
                               "total": total, "reason": "解析为空"}
                    else:
                        file_hash = hashlib.md5(content.encode()).hexdigest()
                        parse_results[fpath] = (content, file_hash)
                except Exception as e:
                    yield {"type": "error", "file": fpath.name, "index": idx,
                           "total": total, "reason": str(e)}

        # Phase 2: serial DB check + INSERT documents
        inserted_doc_ids: list[str] = []
        doc_chunks: list[tuple[Path, str, list[str]]] = []  # (fpath, doc_id, chunks)
        skipped = 0

        for fpath, (content, file_hash) in parse_results.items():
            idx = file_index[fpath]
            doc_id = str(uuid.uuid4())
            with self.db.connect() as conn:
                existing = conn.execute(
                    "SELECT id, title FROM documents WHERE source_path = ? OR file_hash = ?",
                    (str(fpath), file_hash)
                ).fetchone()
                if existing:
                    skipped += 1
                    yield {"type": "skip", "file": fpath.name, "index": idx,
                           "total": total, "reason": "已存在"}
                    continue
                conn.execute(
                    "INSERT INTO documents (id, title, source_path, file_hash) VALUES (?, ?, ?, ?)",
                    (doc_id, fpath.name, str(fpath), file_hash)
                )
            inserted_doc_ids.append(doc_id)
            chunks = self._split_text(content, self.settings.chunk_size, self.settings.chunk_overlap)
            doc_chunks.append((fpath, doc_id, chunks))

        if not doc_chunks:
            yield {"type": "finish", "count": 0, "skipped": skipped, "total": total}
            return

        # Phase 3: cross-file batch embedding
        all_texts: list[str] = []
        chunk_map: list[tuple[str, str]] = []  # (doc_id, chunk_text)
        for _fpath, doc_id, chunks in doc_chunks:
            for chunk in chunks:
                all_texts.append(chunk)
                chunk_map.append((doc_id, chunk))

        yield {"type": "embedding", "chunks": len(all_texts)}

        try:
            embeddings = self.embedder.embed_batch(all_texts)
        except Exception as e:
            with self.db.connect() as conn:
                for doc_id in inserted_doc_ids:
                    conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
            yield {"type": "error", "reason": f"向量化失败: {e}"}
            return

        # Phase 4: write chunks
        for (doc_id, chunk_text), embedding in zip(chunk_map, embeddings):
            chunk_id = str(uuid.uuid4())
            try:
                self.vectorstore.add_chunk(chunk_id, doc_id, chunk_text, embedding)
            except Exception as e:
                logger.error("写入 chunk 失败 doc_id=%s: %s", doc_id, e)

        # Emit done events for successfully indexed files
        for fpath, doc_id, _ in doc_chunks:
            idx = file_index[fpath]
            yield {"type": "done", "file": fpath.name, "index": idx,
                   "total": total, "doc_id": doc_id}

        yield {"type": "finish", "count": len(doc_chunks), "skipped": skipped, "total": total}
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
python3 -m pytest tests/test_routers_knowledge.py::test_ingest_folder_parallel_basic tests/test_routers_knowledge.py::test_ingest_folder_parallel_skip_duplicate tests/test_routers_knowledge.py::test_ingest_folder_parallel_empty_dir tests/test_routers_knowledge.py::test_ingest_folder_parallel_missing_dir tests/test_routers_knowledge.py::test_ingest_folder_parallel_embed_failure_rollback -v
```

Expected: all 5 PASS

- [ ] **Step 5: Run full test suite to check for regressions**

```bash
python3 -m pytest tests/test_routers_knowledge.py -v
```

Expected: all tests PASS

- [ ] **Step 6: Commit**

```bash
git add backend/services/ingest.py tests/test_routers_knowledge.py
git commit -m "feat: add ingest_folder_parallel with parallel parse and batch embed"
```

---

### Task 2: Update `/folder-path/stream` to use `ingest_folder_parallel`

**Files:**
- Modify: `backend/routers/knowledge.py:94-125`
- Test: `tests/test_routers_knowledge.py`

- [ ] **Step 1: Write the failing test**

Add to `tests/test_routers_knowledge.py`:

```python
def test_folder_stream_endpoint(tmp_path, client):
    """Stream endpoint yields scan, start, embedding, done, finish events as SSE."""
    (tmp_path / "x.txt").write_text("content word " * 50)

    with patch("backend.services.ingest.IngestService.ingest_folder_parallel") as mock_gen:
        mock_gen.return_value = iter([
            {"type": "scan", "total": 1, "path": str(tmp_path)},
            {"type": "start", "file": "x.txt", "index": 1, "total": 1},
            {"type": "embedding", "chunks": 3},
            {"type": "done", "file": "x.txt", "index": 1, "total": 1, "doc_id": "abc"},
            {"type": "finish", "count": 1, "skipped": 0, "total": 1},
        ])
        res = client.post(
            "/api/knowledge/folder-path/stream",
            json={"path": str(tmp_path), "recursive": False}
        )

    assert res.status_code == 200
    assert "text/event-stream" in res.headers["content-type"]
    lines = [l for l in res.text.splitlines() if l.startswith("data: ")]
    import json
    events = [json.loads(l[6:]) for l in lines]
    types = [e["type"] for e in events]
    assert types == ["scan", "start", "embedding", "done", "finish"]
```

- [ ] **Step 2: Run test to verify it fails**

```bash
python3 -m pytest tests/test_routers_knowledge.py::test_folder_stream_endpoint -v
```

Expected: FAIL (endpoint still uses old inline logic, patch target not called)

- [ ] **Step 3: Replace the inline `generate()` logic in `/folder-path/stream`**

In `backend/routers/knowledge.py`, replace the `ingest_folder_stream` function (lines 94-125):

```python
    @router.post("/folder-path/stream")
    def ingest_folder_stream(body: PathRequest):
        """SSE 流式接口：并行解析 + 跨文件合并 embedding"""
        import json as _json

        def generate():
            for evt in ingest.ingest_folder_parallel(body.path, recursive=body.recursive):
                yield f"data: {_json.dumps(evt)}\n\n"

        return StreamingResponse(generate(), media_type="text/event-stream")
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
python3 -m pytest tests/test_routers_knowledge.py::test_folder_stream_endpoint -v
```

Expected: PASS

- [ ] **Step 5: Run full test suite**

```bash
python3 -m pytest tests/test_routers_knowledge.py -v
```

Expected: all PASS

- [ ] **Step 6: Commit**

```bash
git add backend/routers/knowledge.py tests/test_routers_knowledge.py
git commit -m "feat: update folder-path/stream to use ingest_folder_parallel"
```

---

### Task 3: Handle `embedding` event in IngestModal.vue

**Files:**
- Modify: `frontend/src/components/IngestModal.vue`

- [ ] **Step 1: Add `embeddingChunks` ref and update log-header template**

In `IngestModal.vue`, in the `<script setup>` section, add after `const recursive = ref(false)`:

```js
const embeddingChunks = ref(0)   // >0 means embedding phase is active
```

- [ ] **Step 2: Update the log-header span to show embedding status**

Replace the log-header content in the template (the `<div class="log-header">` block):

```html
<div class="log-header">
  <span v-if="embeddingChunks > 0">
    ⚙️ 正在向量化 {{ embeddingChunks }} 个块…
  </span>
  <span v-else-if="folderScanTotal > 0">
    📁 共 {{ folderScanTotal }} 个文件 &nbsp;—&nbsp;
    ✅ {{ logDoneCount }} 入库 &nbsp;
    <span v-if="logSkipCount > 0">⚠️ {{ logSkipCount }} 跳过 &nbsp;</span>
    <span v-if="logErrorCount > 0">❌ {{ logErrorCount }} 失败</span>
  </span>
  <span v-else>扫描中…</span>
</div>
```

- [ ] **Step 3: Handle `embedding` event and clear it on `finish`**

In the `submitFolder` function's SSE event handling loop, add the `embedding` case and clear `embeddingChunks` on `finish`:

Locate this block in `submitFolder`:
```js
        if (evt.type === 'scan') {
          folderScanTotal.value = evt.total
```

Add `embedding` and update `finish` handling:
```js
        if (evt.type === 'scan') {
          folderScanTotal.value = evt.total
        } else if (evt.type === 'embedding') {
          embeddingChunks.value = evt.chunks
        } else if (evt.type === 'start') {
          // ... existing start handling unchanged
```

And in the `finish` handler, add `embeddingChunks.value = 0`:
```js
        } else if (evt.type === 'finish') {
          embeddingChunks.value = 0
          result.value = `已入库 ${evt.count} 个，跳过 ${evt.skipped} 个`
          store.indexStatus = 'indexing'
          await store.loadDocuments()
          setTimeout(() => { store.indexStatus = 'synced' }, 5000)
        }
```

Also reset `embeddingChunks` in the `finally` block of `submitFolder` (in case of error):
```js
  } finally {
    stopTimer()
    embeddingChunks.value = 0
    phase.value = 'idle'
  }
```

- [ ] **Step 4: Commit**

```bash
git add frontend/src/components/IngestModal.vue
git commit -m "feat: show embedding progress in folder ingest log header"
```

---

## Self-Review

**Spec coverage check:**
- ✅ 四阶段流水线 → Task 1 `ingest_folder_parallel`
- ✅ workers=4 hardcoded → in method signature default
- ✅ SSE events: scan, start, done, skip, error, embedding, finish → all yielded
- ✅ 解析失败 → caught in `as_completed`, yields `error` event
- ✅ 重复文件 → yields `skip` with `reason='已存在'`
- ✅ 解析为空 → yields `skip` with `reason='解析为空'`
- ✅ embed_batch 失败 → DELETE rollback + error event → Task 1 test covers this
- ✅ `/folder-path/stream` 改用新方法 → Task 2
- ✅ 前端处理 `embedding` 事件 → Task 3
- ✅ 原有 `ingest_folder`、`ingest_file` 不改动 → not touched

**Type consistency:**
- `ingest_folder_parallel` returns `Generator[dict, None, None]` → called with `iter()` in test mock ✅
- `doc_chunks` type `list[tuple[Path, str, list[str]]]` matches usage ✅
- `chunk_map` type `list[tuple[str, str]]` matches zip usage ✅
