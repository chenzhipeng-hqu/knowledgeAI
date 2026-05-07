# File Browser Feature Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在录入弹窗的「本地文件」和「文件夹」tab 增加「📂 浏览…」按钮，点击后后端弹出系统原生文件/目录选择框，返回路径填入输入框。

**Architecture:** 新增 `backend/routers/browse.py` 提供 `POST /api/browse/file` 和 `POST /api/browse/folder` 两个接口，用 `asyncio.to_thread` 在独立线程运行 `tkinter.filedialog`；前端 `api.js` 增加两个调用方法；`IngestModal.vue` 在文件/文件夹 tab 的路径输入框旁增加浏览按钮。

**Tech Stack:** Python tkinter.filedialog, asyncio.to_thread, FastAPI, Vue 3

---

## 文件结构

```
新增：
  backend/routers/browse.py       # POST /api/browse/file 和 /folder
  tests/test_routers_browse.py    # browse 路由测试

修改：
  backend/main.py                 # 注册 make_browse_router()
  frontend/src/api.js             # 增加 browseFile / browseFolder
  frontend/src/components/IngestModal.vue  # 增加浏览按钮
```

---

## Task 1: 后端 browse 路由

**Files:**
- Create: `backend/routers/browse.py`
- Test: `tests/test_routers_browse.py`

- [ ] **Step 1: 写失败测试**

```python
# tests/test_routers_browse.py
import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.routers.browse import make_browse_router
from fastapi import FastAPI


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(make_browse_router())
    return TestClient(app)


def test_browse_file_returns_path(client):
    with patch("backend.routers.browse._open_file_dialog", return_value="/home/user/doc.pdf"):
        res = client.post("/browse/file")
    assert res.status_code == 200
    assert res.json() == {"path": "/home/user/doc.pdf"}


def test_browse_file_returns_empty_on_cancel(client):
    with patch("backend.routers.browse._open_file_dialog", return_value=""):
        res = client.post("/browse/file")
    assert res.status_code == 200
    assert res.json() == {"path": ""}


def test_browse_folder_returns_path(client):
    with patch("backend.routers.browse._open_folder_dialog", return_value="/home/user/notes"):
        res = client.post("/browse/folder")
    assert res.status_code == 200
    assert res.json() == {"path": "/home/user/notes"}


def test_browse_folder_returns_empty_on_cancel(client):
    with patch("backend.routers.browse._open_folder_dialog", return_value=""):
        res = client.post("/browse/folder")
    assert res.status_code == 200
    assert res.json() == {"path": ""}


def test_browse_file_503_when_gui_unavailable(client):
    with patch("backend.routers.browse._open_file_dialog", side_effect=Exception("no display")):
        res = client.post("/browse/file")
    assert res.status_code == 503


def test_browse_folder_503_when_gui_unavailable(client):
    with patch("backend.routers.browse._open_folder_dialog", side_effect=Exception("no display")):
        res = client.post("/browse/folder")
    assert res.status_code == 503
```

- [ ] **Step 2: 运行测试确认失败**

```bash
python3 -m pytest tests/test_routers_browse.py -v 2>&1 | tail -10
```

期望：`ImportError` 或 `ModuleNotFoundError`（文件不存在）

- [ ] **Step 3: 实现 browse.py**

```python
# backend/routers/browse.py
import asyncio
from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/api/browse", tags=["browse"])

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
    path = filedialog.askopenfilename(filetypes=SUPPORTED_FILETYPES)
    root.destroy()
    return path or ""


def _open_folder_dialog() -> str:
    import tkinter as tk
    from tkinter import filedialog
    root = tk.Tk()
    root.withdraw()
    root.wm_attributes("-topmost", True)
    path = filedialog.askdirectory()
    root.destroy()
    return path or ""


def make_browse_router() -> APIRouter:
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
        except Exception as e:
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
        except Exception as e:
            raise HTTPException(status_code=503, detail="GUI 不可用，请手动输入路径")

    return router
```

- [ ] **Step 4: 运行测试确认通过**

```bash
python3 -m pytest tests/test_routers_browse.py -v 2>&1 | tail -10
```

期望：6 passed

- [ ] **Step 5: Commit**

```bash
git add backend/routers/browse.py tests/test_routers_browse.py
git commit -m "feat: add browse API for native file/folder picker via tkinter"
```

---

## Task 2: 注册 browse 路由到 main.py

**Files:**
- Modify: `backend/main.py`

- [ ] **Step 1: 读取当前 main.py 确认 import 区和 include_router 区的位置**

读取文件，找到：
```python
from backend.routers.settings import make_settings_router
```
和：
```python
app.include_router(make_settings_router())
```

- [ ] **Step 2: 修改 main.py**

在 import 区添加（紧接 `make_settings_router` 那行之后）：
```python
from backend.routers.browse import make_browse_router
```

在 `app.include_router(make_settings_router())` 之后添加：
```python
    app.include_router(make_browse_router())
```

- [ ] **Step 3: 运行全部测试确认无回归**

```bash
python3 -m pytest tests/ -v --tb=short 2>&1 | tail -10
```

期望：44 passed（原 38 + 新增 6）

- [ ] **Step 4: Commit**

```bash
git add backend/main.py
git commit -m "feat: register browse router in create_app"
```

---

## Task 3: 前端 api.js 增加 browse 方法

**Files:**
- Modify: `frontend/src/api.js`

- [ ] **Step 1: 在 api.js 末尾（`chatStream` 之后，`}` 闭合之前）追加两个方法**

在 `chatStream` 定义之后、最后的 `}` 之前加入：

```javascript
  // 文件浏览器
  browseFile: () => http.post('/browse/file'),
  browseFolder: () => http.post('/browse/folder'),
```

完整结尾部分应如下：

```javascript
  // 对话流式（返回 fetch response，不用 axios）
  chatStream: async (message, history = [], folder_id = null) => {
    const res = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, history, folder_id })
    })
    return res
  },

  // 文件浏览器
  browseFile: () => http.post('/browse/file'),
  browseFolder: () => http.post('/browse/folder'),
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/api.js
git commit -m "feat: add browseFile and browseFolder API methods"
```

---

## Task 4: IngestModal.vue 增加浏览按钮

**Files:**
- Modify: `frontend/src/components/IngestModal.vue`

- [ ] **Step 1: 修改「本地文件」tab 模板**

将：
```html
      <!-- 本地文件路径 -->
      <div v-if="tab === 'file'" class="tab-content">
        <input v-model="form.path" placeholder="文件绝对路径，如 /home/user/doc.pdf" />
        <input v-model="form.title" placeholder="标题（可选）" />
        <button class="submit" @click="submitFile" :disabled="loading">
          {{ loading ? '索引中…' : '添加' }}
        </button>
      </div>
```

替换为：
```html
      <!-- 本地文件路径 -->
      <div v-if="tab === 'file'" class="tab-content">
        <div class="path-row">
          <input v-model="form.path" placeholder="文件绝对路径，如 /home/user/doc.pdf" />
          <button class="browse-btn" @click="browseFile" :disabled="browsing">
            {{ browsing ? '选择中…' : '📂 浏览…' }}
          </button>
        </div>
        <p v-if="browseError" class="browse-error">{{ browseError }}</p>
        <input v-model="form.title" placeholder="标题（可选）" />
        <button class="submit" @click="submitFile" :disabled="loading">
          {{ loading ? '索引中…' : '添加' }}
        </button>
      </div>
```

- [ ] **Step 2: 修改「文件夹」tab 模板**

将：
```html
      <!-- 本地文件夹路径 -->
      <div v-if="tab === 'folder'" class="tab-content">
        <input v-model="form.path" placeholder="文件夹绝对路径，如 /home/user/notes/" />
        <button class="submit" @click="submitFolder" :disabled="loading">
          {{ loading ? '扫描中…' : '添加文件夹' }}
        </button>
        <p v-if="result" class="result">{{ result }}</p>
      </div>
```

替换为：
```html
      <!-- 本地文件夹路径 -->
      <div v-if="tab === 'folder'" class="tab-content">
        <div class="path-row">
          <input v-model="form.path" placeholder="文件夹绝对路径，如 /home/user/notes/" />
          <button class="browse-btn" @click="browseFolder" :disabled="browsing">
            {{ browsing ? '选择中…' : '📂 浏览…' }}
          </button>
        </div>
        <p v-if="browseError" class="browse-error">{{ browseError }}</p>
        <button class="submit" @click="submitFolder" :disabled="loading">
          {{ loading ? '扫描中…' : '添加文件夹' }}
        </button>
        <p v-if="result" class="result">{{ result }}</p>
      </div>
```

- [ ] **Step 3: 在 `<script setup>` 中增加 browsing/browseError 状态和两个方法**

在现有 `const result = ref('')` 之后加入：
```javascript
const browsing = ref(false)
const browseError = ref('')
```

在现有 `submitFolder` 函数之后加入：
```javascript
async function browseFile() {
  browsing.value = true
  browseError.value = ''
  try {
    const res = await api.browseFile()
    if (res.data.path) {
      form.value.path = res.data.path
    }
  } catch (e) {
    const msg = e.response?.data?.detail
    if (msg) browseError.value = msg
  } finally {
    browsing.value = false
  }
}

async function browseFolder() {
  browsing.value = true
  browseError.value = ''
  try {
    const res = await api.browseFolder()
    if (res.data.path) {
      form.value.path = res.data.path
    }
  } catch (e) {
    const msg = e.response?.data?.detail
    if (msg) browseError.value = msg
  } finally {
    browsing.value = false
  }
}
```

- [ ] **Step 4: 在 `<style scoped>` 末尾增加新样式**

```css
.path-row {
  display: flex; gap: 6px;
}
.path-row input {
  flex: 1;
}
.browse-btn {
  padding: 7px 12px; background: #f5f5f5; border: 1px solid #ddd;
  border-radius: 6px; cursor: pointer; font-size: 13px; white-space: nowrap;
}
.browse-btn:disabled { opacity: 0.6; cursor: not-allowed; }
.browse-btn:hover:not(:disabled) { background: #e8e8e8; }
.browse-error { font-size: 12px; color: #dc2626; }
```

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/IngestModal.vue
git commit -m "feat: add browse button to file and folder ingest tabs"
```

---

## 最终验证

- [ ] 运行全部测试：`python3 -m pytest tests/ -v 2>&1 | tail -5`，期望 44 passed
- [ ] 启动后端：`python3 -m backend.main`
- [ ] 构建或启动前端开发服务器：`cd frontend && npm run dev`
- [ ] 打开录入弹窗 → 「本地文件」tab → 点击「📂 浏览…」→ 系统文件选择框弹出 → 选择文件 → 路径填入输入框
- [ ] 「文件夹」tab 做同样验证
- [ ] 点击取消选择 → 路径输入框不变
