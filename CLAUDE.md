# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Run all tests
python3 -m pytest tests/ -v

# Run a single test file
python3 -m pytest tests/test_routers_knowledge.py -v

# Run a single test
python3 -m pytest tests/test_routers_knowledge.py::test_ingest_paste -v

# Start backend (auto-opens browser at http://localhost:8000)
python3 -m backend.main

# Build frontend
cd frontend && npm install && npm run build

# Frontend dev server (proxies /api to localhost:8000)
cd frontend && npm run dev
```

## Architecture

Single-process local app. Backend is FastAPI, frontend is Vue 3 served as static files from `frontend/dist/` when built. During development, run both servers separately.

### Backend dependency graph

`create_app()` in `backend/main.py` is the single composition root — it instantiates all services and passes them into router factories via closures. Nothing is imported at module level as a singleton.

```text
Settings(config.ini)
    └── LLMService
    └── IngestService
            ├── Database (SQLite + sqlite-vec)
            ├── Embedder (bge-m3, local)
            ├── VectorStore (wraps Database)
            └── parsers.parse_file() — multi-format extraction
```

Routers are created with `make_*_router(deps...)` factory functions. Each factory adds endpoints to a module-level `router = APIRouter(...)` via closures — **do not call `create_app` twice** as routes accumulate on the shared router object.

### Router factories and their dependencies

| Factory | Deps |
|---|---|
| `make_folders_router(db)` | db |
| `make_tags_router(db)` | db |
| `make_knowledge_router(db, ingest)` | db, ingest |
| `make_search_router(db, embedder, vectorstore)` | db, embedder, vectorstore |
| `make_chat_router(db, embedder, vectorstore, llm)` | db, embedder, vectorstore, llm |
| `make_settings_router()` | reads/writes `config.ini` directly |

### Data pipeline

Ingestion: `ingest_file(path)` → `parsers.parse_file(path, llm)` → `_split_text(chunk_size, chunk_overlap)` → `embedder.embed_batch()` → `vectorstore.add_chunk()`

Search/RAG: query → `embedder.embed()` → `vectorstore.search()` → top-K chunks → LLM prompt → streaming response

### Database

SQLite at `data/knowledge.db`. `PRAGMA foreign_keys = ON` is set on every connection in `Database.connect()`. `ON DELETE CASCADE` is declared on all FK relationships (chunks, document_folders, document_tags). Schema is created idempotently via `CREATE TABLE IF NOT EXISTS` on startup — no migration system.

### LLM modes (`config.ini` `[llm] mode`)

All three modes use the `openai` SDK client:

- `ollama` → `base_url=http://localhost:11434/v1`
- `lmstudio` → `base_url=http://localhost:1234/v1`
- `api` → configurable base_url + api_key

Image parsing: vision model first (with `vision_timeout` seconds), falls back to `pytesseract` OCR.

### Tests

Tests use `TestClient` from `fastapi.testclient` against a temporary database. Each test file creates its own `create_app()` instance. The embedder tests (`test_embedder.py`) load the actual bge-m3 model — slow on first run if the model is not cached.

### Browser extension

`browser_extension/` is a Manifest V3 Chrome/Edge extension. `content.js` + `lib/Readability.js` are injected into all pages to extract page text. `popup.js` calls `http://localhost:8000/api` directly. CORS in `main.py` allows `chrome-extension://*` via `allow_origin_regex`.

### Frontend state

Pinia store (`frontend/src/store.js`) holds: current view (`search`/`doc`/`chat`/`settings`), selected folder, search results, chat history. All API calls go through `frontend/src/api.js` (axios, `baseURL: '/api'`). The Vite dev proxy forwards `/api` to `http://localhost:8000`.
