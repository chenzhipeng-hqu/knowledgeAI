# Multi-Protocol LLM Support Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add `api_type` (auto/openai/anthropic) to the `api` LLM mode so the app can talk to both OpenAI-compatible and Anthropic-native API endpoints.

**Architecture:** Add `api_type` config field → extend `LLMService` to hold either an `OpenAI` or `anthropic.Anthropic` client → refactor `chat_stream()` to be a generator → update settings router + test connection router + frontend dropdown.

**Tech Stack:** Python 3.11, FastAPI, `anthropic` SDK (new), `openai` SDK (existing), Vue 3

---

## File Map

| File | Change |
|------|--------|
| `requirements.txt` | Add `anthropic` |
| `backend/config.py` | Add `api_type` property |
| `backend/services/llm.py` | `_resolve_api_type()`, anthropic client support, generator `chat_stream()`, anthropic `generate_tags()`, anthropic `check_vision_support()` |
| `backend/routers/chat.py` | Update `generate()` — iterate `llm.chat_stream()` directly (no more `.choices[0].delta.content`) |
| `backend/routers/settings.py` | `api_type` in `SettingsPayload`, GET, POST |
| `backend/routers/llm.py` | `api_type` in `LLMTestRequest`, `_resolve_api_type()`, anthropic branch, `detected_type` in response |
| `frontend/src/components/SettingsView.vue` | `api_type` dropdown in `api` section, `api_type` in `cfg` defaults, show `detected_type` hint |
| `tests/test_routers_llm.py` | New tests: anthropic success, anthropic failure, auto-detect anthropic.com, auto-detect openai, `detected_type` field |
| `tests/test_llm.py` | New tests: `LLMService.chat_stream` anthropic branch, `LLMService.generate_tags` anthropic branch |

---

### Task 1: Add `anthropic` to requirements and install

**Files:**
- Modify: `requirements.txt`

- [ ] **Step 1: Add `anthropic` to requirements.txt**

Append after the `openai` line:

```text
anthropic==0.28.0
```

- [ ] **Step 2: Install it**

```bash
pip install anthropic==0.28.0
```

Expected: no errors, `anthropic` importable.

- [ ] **Step 3: Verify**

```bash
python -c "import anthropic; print(anthropic.__version__)"
```

Expected: prints a version string.

- [ ] **Step 4: Commit**

```bash
git add requirements.txt
git commit -m "feat: add anthropic SDK to requirements"
```

---

### Task 2: Add `api_type` to config layer

**Files:**
- Modify: `backend/config.py`

- [ ] **Step 1: Write failing test**

Create `tests/test_config.py`:

```python
# tests/test_config.py
import configparser
import tempfile
import os
from backend.config import Settings


def test_api_type_default():
    settings = Settings(config_path="nonexistent.ini")
    assert settings.api_type == "auto"


def test_api_type_reads_from_config():
    cfg = configparser.ConfigParser()
    cfg["llm"] = {"api_type": "anthropic"}
    with tempfile.NamedTemporaryFile(mode="w", suffix=".ini", delete=False) as f:
        cfg.write(f)
        path = f.name
    try:
        settings = Settings(config_path=path)
        assert settings.api_type == "anthropic"
    finally:
        os.unlink(path)
```

- [ ] **Step 2: Run to verify it fails**

```bash
python -m pytest tests/test_config.py -v
```

Expected: `AttributeError: 'Settings' object has no attribute 'api_type'`

- [ ] **Step 3: Add `api_type` property to `Settings`**

In `backend/config.py`, add after the `api_model` property (line 41):

```python
@property
def api_type(self) -> str:
    return self._cfg.get("llm", "api_type", fallback="auto")
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
python -m pytest tests/test_config.py -v
```

Expected: 2 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/config.py tests/test_config.py
git commit -m "feat: add api_type property to Settings"
```

---

### Task 3: Extend LLMService to support anthropic client

**Files:**
- Modify: `backend/services/llm.py`
- Create: `tests/test_llm.py`

This task rewrites `llm.py` in full. The key changes:
- Import `anthropic`
- `_resolve_api_type() -> str` — returns `"openai"` or `"anthropic"`
- `_build_client()` returns `OpenAI | anthropic.Anthropic`
- `chat_stream()` becomes a **generator** (`yield` strings)
- `generate_tags()` supports anthropic client
- `check_vision_support()` supports anthropic client

- [ ] **Step 1: Write failing tests**

Create `tests/test_llm.py`:

```python
# tests/test_llm.py
import pytest
from unittest.mock import MagicMock, patch
from backend.config import Settings
from backend.services.llm import LLMService


def _make_settings(api_type="auto", api_base_url="https://api.example.com"):
    s = MagicMock(spec=Settings)
    s.llm_mode = "api"
    s.api_type = api_type
    s.api_base_url = api_base_url
    s.api_key = "test-key"
    s.api_model = "test-model"
    return s


def test_resolve_api_type_explicit_anthropic():
    s = _make_settings(api_type="anthropic")
    with patch("backend.services.llm.anthropic"):
        svc = LLMService(s)
    assert svc._resolve_api_type() == "anthropic"


def test_resolve_api_type_explicit_openai():
    s = _make_settings(api_type="openai")
    with patch("backend.services.llm.OpenAI"):
        svc = LLMService(s)
    assert svc._resolve_api_type() == "openai"


def test_resolve_api_type_auto_anthropic_url():
    s = _make_settings(api_type="auto", api_base_url="https://api.anthropic.com")
    with patch("backend.services.llm.anthropic"):
        svc = LLMService(s)
    assert svc._resolve_api_type() == "anthropic"


def test_resolve_api_type_auto_other_url():
    s = _make_settings(api_type="auto", api_base_url="https://api.example.com")
    with patch("backend.services.llm.OpenAI"):
        svc = LLMService(s)
    assert svc._resolve_api_type() == "openai"


def test_chat_stream_anthropic_yields_text():
    s = _make_settings(api_type="anthropic")
    mock_anthropic = MagicMock()
    mock_stream_ctx = MagicMock()
    mock_stream_ctx.__enter__ = MagicMock(return_value=MagicMock(text_stream=["hello", " world"]))
    mock_stream_ctx.__exit__ = MagicMock(return_value=False)
    mock_anthropic.Anthropic.return_value.messages.stream.return_value = mock_stream_ctx

    with patch("backend.services.llm.anthropic", mock_anthropic):
        svc = LLMService(s)
        result = list(svc.chat_stream([{"role": "user", "content": "hi"}]))

    assert result == ["hello", " world"]


def test_chat_stream_openai_yields_text():
    s = _make_settings(api_type="openai")
    mock_chunk1 = MagicMock()
    mock_chunk1.choices[0].delta.content = "foo"
    mock_chunk2 = MagicMock()
    mock_chunk2.choices[0].delta.content = None
    mock_openai = MagicMock()
    mock_openai.return_value.chat.completions.create.return_value = [mock_chunk1, mock_chunk2]

    with patch("backend.services.llm.OpenAI", mock_openai):
        svc = LLMService(s)
        result = list(svc.chat_stream([{"role": "user", "content": "hi"}]))

    assert result == ["foo"]


def test_generate_tags_anthropic():
    s = _make_settings(api_type="anthropic")
    mock_anthropic = MagicMock()
    mock_response = MagicMock()
    mock_response.content[0].text = "tag1, tag2, tag3"
    mock_anthropic.Anthropic.return_value.messages.create.return_value = mock_response

    with patch("backend.services.llm.anthropic", mock_anthropic):
        svc = LLMService(s)
        tags = svc.generate_tags("some content")

    assert tags == ["tag1", "tag2", "tag3"]
```

- [ ] **Step 2: Run to verify they fail**

```bash
python -m pytest tests/test_llm.py -v
```

Expected: multiple failures (import error or AttributeError).

- [ ] **Step 3: Rewrite `backend/services/llm.py`**

```python
import base64
import anthropic
from openai import OpenAI
from backend.config import Settings

_VISION_TEST_IMAGE = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
    "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)


def _split_system(messages: list[dict]) -> tuple[str, list[dict]]:
    """Extract system message for Anthropic API."""
    system = ""
    rest = []
    for m in messages:
        if m["role"] == "system" and not system:
            system = m["content"]
        else:
            rest.append(m)
    return system, rest


class LLMService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._vision_supported: bool | None = None
        self.client = self._build_client()

    def _resolve_api_type(self) -> str:
        t = self.settings.api_type
        if t != "auto":
            return t
        if "anthropic.com" in self.settings.api_base_url:
            return "anthropic"
        return "openai"

    def _build_client(self):
        mode = self.settings.llm_mode
        if mode == "ollama":
            return OpenAI(
                base_url=f"{self.settings.ollama_base_url}/v1",
                api_key="ollama",
            )
        elif mode == "lmstudio":
            return OpenAI(
                base_url=self.settings.lmstudio_base_url,
                api_key="lm-studio",
            )
        else:  # api
            if self._resolve_api_type() == "anthropic":
                return anthropic.Anthropic(
                    base_url=self.settings.api_base_url,
                    api_key=self.settings.api_key,
                )
            return OpenAI(
                base_url=self.settings.api_base_url,
                api_key=self.settings.api_key,
            )

    def _get_model(self) -> str:
        mode = self.settings.llm_mode
        if mode == "ollama":
            return self.settings.ollama_model
        elif mode == "lmstudio":
            return self.settings.lmstudio_model
        return self.settings.api_model

    def check_vision_support(self) -> bool:
        if self._vision_supported is not None:
            return self._vision_supported
        try:
            if isinstance(self.client, anthropic.Anthropic):
                self.client.messages.create(
                    model=self._get_model(),
                    messages=[{
                        "role": "user",
                        "content": [
                            {"type": "text", "text": "reply ok"},
                            {
                                "type": "image",
                                "source": {
                                    "type": "base64",
                                    "media_type": "image/png",
                                    "data": _VISION_TEST_IMAGE,
                                },
                            },
                        ],
                    }],
                    max_tokens=5,
                )
            else:
                self.client.chat.completions.create(
                    model=self._get_model(),
                    messages=[{
                        "role": "user",
                        "content": [
                            {"type": "text", "text": "reply ok"},
                            {"type": "image_url", "image_url": {
                                "url": f"data:image/png;base64,{_VISION_TEST_IMAGE}"
                            }},
                        ]
                    }],
                    max_tokens=5,
                    timeout=self.settings.vision_timeout,
                )
            self._vision_supported = True
        except Exception:
            self._vision_supported = False
        return self._vision_supported

    def build_rag_prompt(self, question: str, context_chunks: list[str]) -> str:
        context = "\n\n---\n\n".join(context_chunks)
        return (
            f"你是一个知识库助手，根据以下参考资料回答问题。\n"
            f"如果参考资料中没有相关信息，请说明你不确定。\n\n"
            f"参考资料：\n{context}\n\n"
            f"问题：{question}"
        )

    def chat_stream(self, messages: list[dict]):
        if isinstance(self.client, anthropic.Anthropic):
            system, msgs = _split_system(messages)
            with self.client.messages.stream(
                model=self._get_model(),
                system=system,
                messages=msgs,
                max_tokens=4096,
            ) as stream:
                for text in stream.text_stream:
                    yield text
        else:
            stream = self.client.chat.completions.create(
                model=self._get_model(),
                messages=messages,
                stream=True,
            )
            for chunk in stream:
                delta = chunk.choices[0].delta.content
                if delta:
                    yield delta

    def generate_tags(self, content: str) -> list[str]:
        try:
            if isinstance(self.client, anthropic.Anthropic):
                response = self.client.messages.create(
                    model=self._get_model(),
                    messages=[{
                        "role": "user",
                        "content": (
                            f"为以下文本生成3-5个关键词标签，只返回标签列表，用逗号分隔，不要其他内容：\n\n{content[:2000]}"
                        )
                    }],
                    max_tokens=100,
                )
                tags_str = response.content[0].text.strip()
            else:
                response = self.client.chat.completions.create(
                    model=self._get_model(),
                    messages=[{
                        "role": "user",
                        "content": (
                            f"为以下文本生成3-5个关键词标签，只返回标签列表，用逗号分隔，不要其他内容：\n\n{content[:2000]}"
                        )
                    }],
                    max_tokens=100,
                )
                tags_str = response.choices[0].message.content.strip()
            return [t.strip() for t in tags_str.split(",") if t.strip()]
        except Exception:
            return []
```

- [ ] **Step 4: Run tests**

```bash
python -m pytest tests/test_llm.py -v
```

Expected: all 7 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/services/llm.py tests/test_llm.py
git commit -m "feat: add anthropic SDK support to LLMService, chat_stream becomes generator"
```

---

### Task 4: Update chat router to use generator `chat_stream()`

**Files:**
- Modify: `backend/routers/chat.py`

`chat_stream()` is now a generator that yields strings directly. The `generate()` function inside `chat.py` currently accesses `.choices[0].delta.content` which no longer applies.

- [ ] **Step 1: Update `generate()` in `backend/routers/chat.py`**

Replace the current `generate()` function (lines 61-69):

```python
def generate():
    try:
        stream = llm.chat_stream(messages)
        for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta
    except Exception as e:
        yield f"\n[错误：{str(e)}]"
```

With:

```python
def generate():
    try:
        for text in llm.chat_stream(messages):
            yield text
    except Exception as e:
        yield f"\n[错误：{str(e)}]"
```

- [ ] **Step 2: Run all tests to verify nothing broke**

```bash
python -m pytest tests/ -v --ignore=tests/test_embedder.py
```

Expected: all tests PASS (test_llm.py + test_routers_llm.py + others).

- [ ] **Step 3: Commit**

```bash
git add backend/routers/chat.py
git commit -m "fix: update chat router to iterate chat_stream() generator directly"
```

---

### Task 5: Add `api_type` to settings router

**Files:**
- Modify: `backend/routers/settings.py`

- [ ] **Step 1: Write failing test**

Add to a new file `tests/test_routers_settings.py`:

```python
# tests/test_routers_settings.py
import pytest
import tempfile
import os
from fastapi.testclient import TestClient
from backend.main import create_app


@pytest.fixture
def client():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    app = create_app(db_path=db_path)
    with TestClient(app) as c:
        yield c
    os.unlink(db_path)


def test_get_settings_has_api_type(client):
    res = client.get("/api/settings")
    assert res.status_code == 200
    assert "api_type" in res.json()
    assert res.json()["api_type"] == "auto"


def test_save_and_reload_api_type(client):
    payload = client.get("/api/settings").json()
    payload["api_type"] = "anthropic"
    res = client.post("/api/settings", json=payload)
    assert res.status_code == 200
    assert res.json()["ok"] is True
    res2 = client.get("/api/settings")
    assert res2.json()["api_type"] == "anthropic"
```

- [ ] **Step 2: Run to verify it fails**

```bash
python -m pytest tests/test_routers_settings.py -v
```

Expected: `KeyError: 'api_type'` or assertion error.

- [ ] **Step 3: Update `backend/routers/settings.py`**

Add `api_type: str = "auto"` to `SettingsPayload` (after `api_model`):

```python
class SettingsPayload(BaseModel):
    llm_mode: str = "ollama"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3"
    lmstudio_base_url: str = "http://localhost:1234/v1"
    lmstudio_model: str = "local-model"
    api_base_url: str = "https://api.anthropic.com"
    api_key: str = ""
    api_model: str = "claude-sonnet-4-6"
    api_type: str = "auto"
    chunk_size: int = 512
    chunk_overlap: int = 64
    top_k: int = 5
    watcher_mode: str = "auto"
    watcher_interval: int = 60
    use_langchain: bool = False
    vision_timeout: int = 10
```

Add `"api_type"` to `get_settings()` return dict (after `api_model` key):

```python
"api_type": cfg.get("llm", "api_type", fallback="auto"),
```

Add `cfg.set("llm", "api_type", body.api_type)` to `save_settings()` (after `cfg.set("llm", "api_model", ...)`):

```python
cfg.set("llm", "api_type", body.api_type)
```

- [ ] **Step 4: Run tests**

```bash
python -m pytest tests/test_routers_settings.py -v
```

Expected: 2 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/routers/settings.py tests/test_routers_settings.py
git commit -m "feat: add api_type to settings router"
```

---

### Task 6: Update test connection router for anthropic support

**Files:**
- Modify: `backend/routers/llm.py`
- Modify: `tests/test_routers_llm.py`

- [ ] **Step 1: Write failing tests**

Append to `tests/test_routers_llm.py`:

```python
PAYLOAD_WITH_API_TYPE = {
    **PAYLOAD,
    "api_type": "auto",
}


def test_llm_test_anthropic_success(client):
    payload = {
        **PAYLOAD,
        "llm_mode": "api",
        "api_base_url": "https://api.anthropic.com",
        "api_key": "sk-ant-test",
        "api_model": "claude-sonnet-4-6",
        "api_type": "anthropic",
    }
    mock_response = MagicMock()
    mock_response.content[0].text = "Hello!"
    mock_client = MagicMock()
    mock_client.messages.create.return_value = mock_response

    with patch("backend.routers.llm.anthropic") as mock_ant:
        mock_ant.Anthropic.return_value = mock_client
        res = client.post("/api/llm/test", json=payload)

    assert res.status_code == 200
    data = res.json()
    assert data["ok"] is True
    assert data["reply"] == "Hello!"
    assert data["detected_type"] == "anthropic"


def test_llm_test_anthropic_failure(client):
    payload = {
        **PAYLOAD,
        "llm_mode": "api",
        "api_type": "anthropic",
        "api_key": "bad-key",
    }
    with patch("backend.routers.llm.anthropic") as mock_ant:
        mock_ant.Anthropic.side_effect = Exception("Auth error")
        res = client.post("/api/llm/test", json=payload)

    assert res.status_code == 200
    data = res.json()
    assert data["ok"] is False
    assert "Auth error" in data["error"]


def test_llm_test_auto_detects_anthropic_url(client):
    payload = {
        **PAYLOAD,
        "llm_mode": "api",
        "api_base_url": "https://api.anthropic.com/v1",
        "api_type": "auto",
    }
    mock_response = MagicMock()
    mock_response.content[0].text = "ok"
    mock_client = MagicMock()
    mock_client.messages.create.return_value = mock_response

    with patch("backend.routers.llm.anthropic") as mock_ant:
        mock_ant.Anthropic.return_value = mock_client
        res = client.post("/api/llm/test", json=payload)

    assert res.status_code == 200
    data = res.json()
    assert data["ok"] is True
    assert data["detected_type"] == "anthropic"


def test_llm_test_auto_detects_openai_url(client):
    payload = {**PAYLOAD, "llm_mode": "api", "api_type": "auto"}
    mock_response = MagicMock()
    mock_response.choices[0].message.content = "ok"
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = mock_response

    with patch("backend.routers.llm.OpenAI", return_value=mock_client):
        res = client.post("/api/llm/test", json=payload)

    assert res.status_code == 200
    data = res.json()
    assert data["ok"] is True
    assert data["detected_type"] == "openai"


def test_llm_test_returns_detected_type_for_ollama(client):
    mock_response = MagicMock()
    mock_response.choices[0].message.content = "ok"
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = mock_response

    with patch("backend.routers.llm.OpenAI", return_value=mock_client):
        res = client.post("/api/llm/test", json={**PAYLOAD, "api_type": "auto"})

    assert res.status_code == 200
    # ollama uses openai SDK
    assert "detected_type" in res.json()
```

- [ ] **Step 2: Run to verify they fail**

```bash
python -m pytest tests/test_routers_llm.py::test_llm_test_anthropic_success -v
```

Expected: FAIL (no `api_type` field, no anthropic branch).

- [ ] **Step 3: Rewrite `backend/routers/llm.py`**

```python
# backend/routers/llm.py
import anthropic
from fastapi import APIRouter
from pydantic import BaseModel
from openai import OpenAI


class LLMTestRequest(BaseModel):
    llm_mode: str
    ollama_base_url: str
    ollama_model: str
    lmstudio_base_url: str
    lmstudio_model: str
    api_base_url: str
    api_key: str
    api_model: str
    api_type: str = "auto"


def _resolve_api_type(req: LLMTestRequest) -> str:
    if req.api_type != "auto":
        return req.api_type
    if "anthropic.com" in req.api_base_url:
        return "anthropic"
    return "openai"


def make_llm_router() -> APIRouter:
    router = APIRouter(prefix="/api/llm", tags=["llm"])

    @router.post("/test")
    async def test_llm(req: LLMTestRequest):
        try:
            if req.llm_mode == "ollama":
                client = OpenAI(
                    base_url=f"{req.ollama_base_url}/v1",
                    api_key="ollama",
                )
                model = req.ollama_model
                response = client.chat.completions.create(
                    model=model,
                    messages=[{"role": "user", "content": "reply ok"}],
                    max_tokens=5,
                    timeout=10,
                )
                if not hasattr(response, "choices"):
                    preview = str(response)[:120]
                    raise ValueError(f"服务器返回了非 API 响应（可能是登录页或错误页）：{preview}")
                reply = response.choices[0].message.content.strip()
                return {"ok": True, "reply": reply, "detected_type": "openai"}

            elif req.llm_mode == "lmstudio":
                client = OpenAI(
                    base_url=req.lmstudio_base_url,
                    api_key="lm-studio",
                )
                model = req.lmstudio_model
                response = client.chat.completions.create(
                    model=model,
                    messages=[{"role": "user", "content": "reply ok"}],
                    max_tokens=5,
                    timeout=10,
                )
                if not hasattr(response, "choices"):
                    preview = str(response)[:120]
                    raise ValueError(f"服务器返回了非 API 响应（可能是登录页或错误页）：{preview}")
                reply = response.choices[0].message.content.strip()
                return {"ok": True, "reply": reply, "detected_type": "openai"}

            elif req.llm_mode == "api":
                resolved = _resolve_api_type(req)
                if resolved == "anthropic":
                    client = anthropic.Anthropic(
                        base_url=req.api_base_url,
                        api_key=req.api_key,
                    )
                    response = client.messages.create(
                        model=req.api_model,
                        messages=[{"role": "user", "content": "reply ok"}],
                        max_tokens=5,
                    )
                    reply = response.content[0].text.strip()
                else:
                    client = OpenAI(
                        base_url=req.api_base_url,
                        api_key=req.api_key,
                    )
                    response = client.chat.completions.create(
                        model=req.api_model,
                        messages=[{"role": "user", "content": "reply ok"}],
                        max_tokens=5,
                        timeout=10,
                    )
                    if not hasattr(response, "choices"):
                        preview = str(response)[:120]
                        raise ValueError(f"服务器返回了非 API 响应（可能是登录页或错误页）：{preview}")
                    reply = response.choices[0].message.content.strip()
                return {"ok": True, "reply": reply, "detected_type": resolved}

            else:
                return {"ok": False, "error": f"unknown llm_mode: {req.llm_mode}"}

        except Exception as e:
            error_msg = str(e)[:200]
            if req.api_key:
                error_msg = error_msg.replace(req.api_key, "[REDACTED]")
            return {"ok": False, "error": error_msg}

    return router
```

- [ ] **Step 4: Run all llm router tests**

```bash
python -m pytest tests/test_routers_llm.py -v
```

Expected: all 12 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/routers/llm.py tests/test_routers_llm.py
git commit -m "feat: add anthropic support and detected_type to LLM test connection"
```

---

### Task 7: Add `api_type` dropdown to frontend settings

**Files:**
- Modify: `frontend/src/components/SettingsView.vue`

- [ ] **Step 1: Add `api_type` to `cfg` defaults**

In the `<script setup>` section, inside `cfg = ref({...})`, add after `api_model`:

```javascript
api_type: 'auto',
```

Full updated cfg block:

```javascript
const cfg = ref({
  llm_mode: 'ollama',
  ollama_base_url: 'http://localhost:11434',
  ollama_model: 'llama3',
  lmstudio_base_url: 'http://localhost:1234/v1',
  lmstudio_model: 'local-model',
  api_base_url: 'https://api.anthropic.com',
  api_key: '',
  api_model: 'claude-sonnet-4-6',
  api_type: 'auto',
  chunk_size: 512,
  chunk_overlap: 64,
  top_k: 5,
  watcher_mode: 'auto',
  watcher_interval: 60,
  use_langchain: false,
  vision_timeout: 10,
})
```

- [ ] **Step 2: Add `api_type` dropdown in template**

Inside `<template v-if="cfg.llm_mode === 'api'">` (currently lines 37-50), add a new field between `API 地址` and `API Key`:

```html
<template v-if="cfg.llm_mode === 'api'">
  <div class="field">
    <label>API 地址</label>
    <input v-model="cfg.api_base_url" />
  </div>
  <div class="field">
    <label>API 类型</label>
    <select v-model="cfg.api_type">
      <option value="auto">自动检测</option>
      <option value="openai">OpenAI 兼容</option>
      <option value="anthropic">Anthropic</option>
    </select>
  </div>
  <div class="field">
    <label>API Key</label>
    <input type="password" v-model="cfg.api_key" />
  </div>
  <div class="field">
    <label>模型名称</label>
    <input v-model="cfg.api_model" />
  </div>
</template>
```

- [ ] **Step 3: Show `detected_type` hint in test result**

Update the `testResult` span to include the detected type when present. Replace:

```html
<span v-if="testResult" :class="testResult.ok ? 'test-ok' : 'test-err'">
  {{ testResult.ok ? `✅ 模型回复：${testResult.reply}` : `❌ 连接失败：${testResult.error}` }}
</span>
```

With:

```html
<span v-if="testResult" :class="testResult.ok ? 'test-ok' : 'test-err'">
  {{ testResult.ok
    ? `✅ 模型回复：${testResult.reply}${testResult.detected_type ? ` (检测为 ${testResult.detected_type})` : ''}`
    : `❌ 连接失败：${testResult.error}` }}
</span>
```

- [ ] **Step 4: Build frontend to verify no compile errors**

```bash
cd frontend && npm run build
```

Expected: build succeeds, no errors.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/SettingsView.vue
git commit -m "feat: add api_type dropdown and detected_type hint to settings view"
```

---

### Task 8: Full test suite verification

**Files:** (none modified, verification only)

- [ ] **Step 1: Run all tests except embedder**

```bash
python -m pytest tests/ -v --ignore=tests/test_embedder.py
```

Expected: all tests PASS. Count should include:
- `test_config.py`: 2 tests
- `test_llm.py`: 7 tests
- `test_routers_llm.py`: 12 tests
- `test_routers_settings.py`: 2 tests
- `test_routers_folders.py`: 4 tests
- `test_routers_knowledge.py`: existing tests

- [ ] **Step 2: If any failures, fix before proceeding**

Read the error output carefully. Most likely causes:
- `test_llm_test_api_mode` may fail if `PAYLOAD` in `test_routers_llm.py` is missing `api_type` key — add `"api_type": "auto"` to `PAYLOAD`.
- `test_llm_test_success` / `test_llm_test_failure` use the `ollama` mode payload, unaffected.

- [ ] **Step 3: Commit any fixes**

```bash
git add -p
git commit -m "fix: test suite adjustments for api_type field"
```

---
