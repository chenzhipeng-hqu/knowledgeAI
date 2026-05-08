# 文档自动分类与标签管理 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 入库后 LLM 推荐标签/分类供用户多选确认，同时在 DocView 支持内联增删标签/分类。

**Architecture:** 后端新增 `suggest` 和 `meta` 两个路由 + `LLMService.generate_folders()`；前端 IngestModal 在入库成功后切换至确认面板，DocView 右侧元数据栏改为可编辑。

**Tech Stack:** FastAPI, Pydantic v2, SQLite, Vue 3 Composition API, axios

---

## File Map

| 文件 | 变更 |
|------|------|
| `backend/services/llm.py` | 新增 `generate_folders()` 方法 |
| `backend/routers/knowledge.py` | 新增 `suggest` 和 `meta` 两个路由 |
| `backend/models.py` | 新增 `MetaUpdate` Pydantic model |
| `frontend/src/api.js` | 新增 `suggestMeta`、`updateMeta` |
| `frontend/src/components/IngestModal.vue` | 新增确认面板状态机 |
| `frontend/src/components/DocView.vue` | 内联编辑标签/分类 |
| `tests/test_routers_knowledge.py` | 新增 suggest / meta 测试 |
| `tests/test_llm.py` | 新增 generate_folders 测试 |

---

### Task 1: 新增 `LLMService.generate_folders()`

**Files:**
- Modify: `backend/services/llm.py`
- Modify: `tests/test_llm.py`

- [ ] **Step 1: 写失败测试**

在 `tests/test_llm.py` 末尾追加：

```python
def test_generate_folders_openai():
    s = _make_settings(api_type="openai")
    mock_response = MagicMock()
    mock_response.choices[0].message.content = "硬件文档, MCU 参考"
    mock_openai = MagicMock()
    mock_openai.return_value.chat.completions.create.return_value = mock_response

    with patch("backend.services.llm.OpenAI", mock_openai):
        svc = LLMService(s)
        folders = svc.generate_folders("some content about MCU")

    assert folders == ["硬件文档", "MCU 参考"]


def test_generate_folders_anthropic():
    s = _make_settings(api_type="anthropic")
    mock_anthropic = MagicMock()
    mock_response = MagicMock()
    mock_response.content[0].text = "嵌入式, ARM"
    mock_anthropic.Anthropic.return_value.messages.create.return_value = mock_response

    with patch("backend.services.llm.anthropic", mock_anthropic):
        svc = LLMService(s)
        folders = svc.generate_folders("some content")

    assert folders == ["嵌入式", "ARM"]


def test_generate_folders_returns_empty_on_failure():
    s = _make_settings(api_type="openai")
    mock_openai = MagicMock()
    mock_openai.return_value.chat.completions.create.side_effect = Exception("fail")

    with patch("backend.services.llm.OpenAI", mock_openai):
        svc = LLMService(s)
        folders = svc.generate_folders("content")

    assert folders == []
```

- [ ] **Step 2: 运行确认失败**

```bash
python3 -m pytest tests/test_llm.py::test_generate_folders_openai -v
```

Expected: `AttributeError: 'LLMService' object has no attribute 'generate_folders'`

- [ ] **Step 3: 在 `backend/services/llm.py` 末尾追加方法**

在 `generate_tags()` 方法后面加：

```python
def generate_folders(self, content: str) -> list[str]:
    try:
        prompt = (
            f"为以下文档推荐1-3个分类名称（如"技术文档"、"MCU参考"），"
            f"只返回分类名称列表，用逗号分隔，不要其他内容：\n\n{content[:2000]}"
        )
        if self._is_anthropic:
            response = self.client.messages.create(
                model=self._get_model(),
                messages=[{"role": "user", "content": prompt}],
                max_tokens=100,
            )
            folders_str = response.content[0].text.strip()
        else:
            response = self.client.chat.completions.create(
                model=self._get_model(),
                messages=[{"role": "user", "content": prompt}],
                max_tokens=100,
            )
            folders_str = response.choices[0].message.content.strip()
        return [f.strip() for f in folders_str.split(",") if f.strip()]
    except Exception:
        return []
```

- [ ] **Step 4: 运行测试确认通过**

```bash
python3 -m pytest tests/test_llm.py -v
```

Expected: all tests PASS（原有 7 个 + 新增 3 个 = 10 个）

- [ ] **Step 5: 提交**

```bash
git add backend/services/llm.py tests/test_llm.py
git commit -m "feat: add LLMService.generate_folders()"
```

---

### Task 2: 新增 `MetaUpdate` model 和后端路由

**Files:**
- Modify: `backend/models.py`
- Modify: `backend/routers/knowledge.py`
- Modify: `backend/main.py`（路由签名改变，需传入 `llm`）
- Modify: `tests/test_routers_knowledge.py`

**背景：**
- `knowledge.py` 路由由 `make_knowledge_router(db, ingest)` 创建，需改为 `make_knowledge_router(db, ingest, llm)` 以调用 `llm.generate_tags()` 和 `llm.generate_folders()`
- `main.py` 中调用处同步更新

**注意：** `make_knowledge_router` 内部 `router = APIRouter(...)` 已经在工厂函数内部（之前的 bug 修复），不要移到外面。

- [ ] **Step 1: 写失败测试**

在 `tests/test_routers_knowledge.py` 末尾追加：

```python
def test_suggest_returns_tags_and_folders(client):
    from unittest.mock import patch
    doc_res = client.post("/api/knowledge/paste", json={
        "title": "MCU手册", "content": "GD32 ARM Cortex-M4 单片机参考手册"
    })
    doc_id = doc_res.json()["id"]

    with patch("backend.routers.knowledge.llm_suggest") as mock_suggest:
        mock_suggest.return_value = (["单片机", "ARM"], ["硬件文档"])
        res = client.post(f"/api/knowledge/{doc_id}/suggest")

    assert res.status_code == 200
    data = res.json()
    assert "tags" in data
    assert "folders" in data


def test_suggest_returns_404_for_missing_doc(client):
    res = client.post("/api/knowledge/nonexistent-id/suggest")
    assert res.status_code == 404


def test_meta_add_tags(client):
    doc_res = client.post("/api/knowledge/paste", json={
        "title": "测试", "content": "内容"
    })
    doc_id = doc_res.json()["id"]

    res = client.post(f"/api/knowledge/{doc_id}/meta", json={
        "add_tags": ["python", "fastapi"],
        "remove_tags": [],
        "add_folders": [],
        "remove_folders": [],
    })
    assert res.status_code == 200
    assert res.json()["ok"] is True

    docs = client.get("/api/knowledge").json()
    doc = next(d for d in docs if d["id"] == doc_id)
    assert "python" in doc["tags"]
    assert "fastapi" in doc["tags"]


def test_meta_remove_tags(client):
    doc_res = client.post("/api/knowledge/paste", json={
        "title": "测试2", "content": "内容"
    })
    doc_id = doc_res.json()["id"]
    client.post(f"/api/knowledge/{doc_id}/meta", json={
        "add_tags": ["删除测试"], "remove_tags": [], "add_folders": [], "remove_folders": [],
    })

    res = client.post(f"/api/knowledge/{doc_id}/meta", json={
        "add_tags": [], "remove_tags": ["删除测试"], "add_folders": [], "remove_folders": [],
    })
    assert res.status_code == 200

    docs = client.get("/api/knowledge").json()
    doc = next(d for d in docs if d["id"] == doc_id)
    assert "删除测试" not in doc["tags"]


def test_meta_add_folders(client):
    doc_res = client.post("/api/knowledge/paste", json={
        "title": "分类测试", "content": "内容"
    })
    doc_id = doc_res.json()["id"]

    res = client.post(f"/api/knowledge/{doc_id}/meta", json={
        "add_tags": [], "remove_tags": [],
        "add_folders": ["新建分类"],
        "remove_folders": [],
    })
    assert res.status_code == 200

    docs = client.get("/api/knowledge").json()
    doc = next(d for d in docs if d["id"] == doc_id)
    assert "新建分类" in doc["folders"]


def test_meta_remove_folders(client):
    doc_res = client.post("/api/knowledge/paste", json={
        "title": "分类删除测试", "content": "内容"
    })
    doc_id = doc_res.json()["id"]
    client.post(f"/api/knowledge/{doc_id}/meta", json={
        "add_tags": [], "remove_tags": [],
        "add_folders": ["待删除分类"],
        "remove_folders": [],
    })
    res = client.post(f"/api/knowledge/{doc_id}/meta", json={
        "add_tags": [], "remove_tags": [],
        "add_folders": [],
        "remove_folders": ["待删除分类"],
    })
    assert res.status_code == 200

    docs = client.get("/api/knowledge").json()
    doc = next(d for d in docs if d["id"] == doc_id)
    assert "待删除分类" not in doc["folders"]


def test_meta_returns_404_for_missing_doc(client):
    res = client.post("/api/knowledge/nonexistent/meta", json={
        "add_tags": ["x"], "remove_tags": [], "add_folders": [], "remove_folders": [],
    })
    assert res.status_code == 404
```

- [ ] **Step 2: 运行确认失败**

```bash
python3 -m pytest tests/test_routers_knowledge.py::test_meta_add_tags -v
```

Expected: 404 or attribute error（路由不存在）

- [ ] **Step 3: 在 `backend/models.py` 新增 `MetaUpdate`**

在文件末尾追加：

```python
class MetaUpdate(BaseModel):
    add_tags: List[str] = []
    remove_tags: List[str] = []
    add_folders: List[str] = []
    remove_folders: List[str] = []
```

- [ ] **Step 4: 修改 `backend/routers/knowledge.py`**

在文件顶部 import 区新增：

```python
import uuid as _uuid
from backend.models import MetaUpdate
from backend.services.llm import LLMService
```

修改工厂函数签名（第26行）：

```python
def make_knowledge_router(db: Database, ingest: IngestService, llm: LLMService) -> APIRouter:
```

在工厂函数 `router = APIRouter(...)` 行之后，`@router.post("/paste")` 之前，添加辅助函数：

```python
    def llm_suggest(doc_id: str) -> tuple[list[str], list[str]]:
        """从 chunks 拼接前3000字，调LLM推荐标签和分类，任一失败返回空列表。"""
        with db.connect() as conn:
            rows = conn.execute(
                "SELECT content FROM chunks WHERE doc_id = ? ORDER BY rowid LIMIT 20",
                (doc_id,)
            ).fetchall()
        content = " ".join(r["content"] for r in rows)[:3000]
        tags = llm.generate_tags(content)
        folders = llm.generate_folders(content)
        return tags, folders
```

在 `@router.delete("/{doc_id}/folders/{folder_id}")` 路由之后，`return router` 之前，添加两个新路由：

```python
    @router.post("/{doc_id}/suggest")
    def suggest_meta(doc_id: str):
        with db.connect() as conn:
            row = conn.execute("SELECT id FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Document not found")
        try:
            tags, folders = llm_suggest(doc_id)
        except Exception:
            tags, folders = [], []
        return {"tags": tags, "folders": folders}

    @router.post("/{doc_id}/meta")
    def update_meta(doc_id: str, body: MetaUpdate):
        with db.connect() as conn:
            row = conn.execute("SELECT id FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Document not found")

        with db.connect() as conn:
            # add_tags
            for name in body.add_tags:
                existing = conn.execute("SELECT id FROM tags WHERE name = ?", (name,)).fetchone()
                tag_id = existing["id"] if existing else str(_uuid.uuid4())
                if not existing:
                    conn.execute("INSERT INTO tags (id, name) VALUES (?, ?)", (tag_id, name))
                conn.execute(
                    "INSERT OR IGNORE INTO document_tags (doc_id, tag_id) VALUES (?, ?)",
                    (doc_id, tag_id)
                )
            # remove_tags
            for name in body.remove_tags:
                existing = conn.execute("SELECT id FROM tags WHERE name = ?", (name,)).fetchone()
                if existing:
                    conn.execute(
                        "DELETE FROM document_tags WHERE doc_id = ? AND tag_id = ?",
                        (doc_id, existing["id"])
                    )
            # add_folders
            for name in body.add_folders:
                existing = conn.execute("SELECT id FROM folders WHERE name = ?", (name,)).fetchone()
                folder_id = existing["id"] if existing else str(_uuid.uuid4())
                if not existing:
                    conn.execute(
                        "INSERT INTO folders (id, name, parent_id) VALUES (?, ?, NULL)",
                        (folder_id, name)
                    )
                conn.execute(
                    "INSERT OR IGNORE INTO document_folders (doc_id, folder_id) VALUES (?, ?)",
                    (doc_id, folder_id)
                )
            # remove_folders
            for name in body.remove_folders:
                existing = conn.execute("SELECT id FROM folders WHERE name = ?", (name,)).fetchone()
                if existing:
                    conn.execute(
                        "DELETE FROM document_folders WHERE doc_id = ? AND folder_id = ?",
                        (doc_id, existing["id"])
                    )
        return {"ok": True}
```

- [ ] **Step 5: 更新 `backend/main.py` 中的路由注册**

将第77行：

```python
    app.include_router(make_knowledge_router(db, ingest))
```

改为：

```python
    app.include_router(make_knowledge_router(db, ingest, llm))
```

- [ ] **Step 6: 运行测试确认通过**

```bash
python3 -m pytest tests/test_routers_knowledge.py -v
```

Expected: 原有 4 个 + 新增 7 个 = 11 个全部 PASS

- [ ] **Step 7: 提交**

```bash
git add backend/models.py backend/routers/knowledge.py backend/main.py tests/test_routers_knowledge.py
git commit -m "feat: add suggest and meta endpoints to knowledge router"
```

---

### Task 3: 前端 api.js 新增两个方法

**Files:**
- Modify: `frontend/src/api.js`

- [ ] **Step 1: 在 `frontend/src/api.js` 的 `testLLM` 行之前追加两个方法**

```javascript
  // 文档推荐标签/分类（不写库）
  suggestMeta: (doc_id) => http.post(`/knowledge/${doc_id}/suggest`),
  // 批量写标签/分类
  updateMeta: (doc_id, payload) => http.post(`/knowledge/${doc_id}/meta`, payload),
```

完整 api.js 末尾应为：

```javascript
  // 文件浏览器
  browseFile: () => http.post('/browse/file'),
  browseFolder: () => http.post('/browse/folder'),

  // 文档推荐标签/分类（不写库）
  suggestMeta: (doc_id) => http.post(`/knowledge/${doc_id}/suggest`),
  // 批量写标签/分类
  updateMeta: (doc_id, payload) => http.post(`/knowledge/${doc_id}/meta`, payload),

  // LLM 连接测试
  testLLM: (cfg) => http.post('/llm/test', cfg),
}
```

- [ ] **Step 2: 提交**

```bash
git add frontend/src/api.js
git commit -m "feat: add suggestMeta and updateMeta to api.js"
```

---

### Task 4: IngestModal 确认面板

**Files:**
- Modify: `frontend/src/components/IngestModal.vue`

当前文件的 `submitPaste()` 和 `submitFile()` 在成功后直接 `emit('close')`。本任务改为：入库成功后切换到 `confirming` 状态，展示推荐结果供用户多选确认。

**状态：** `idle | loading | confirming`（用 `ref<string>` 管理）

- [ ] **Step 1: 完整重写 `frontend/src/components/IngestModal.vue`**

```vue
<!-- frontend/src/components/IngestModal.vue -->
<template>
  <div class="modal-overlay" @click.self="$emit('close')">
    <div class="modal">
      <h3>添加到知识库</h3>

      <!-- 确认面板 -->
      <div v-if="phase === 'confirming'" class="confirm-panel">
        <p class="confirm-title">✅ 已入库：{{ confirmedTitle }}</p>

        <div class="suggest-cols">
          <!-- 标签列 -->
          <div class="suggest-col">
            <div class="col-label">标签</div>
            <div v-if="suggestLoading" class="spinner">加载推荐中…</div>
            <div v-else>
              <label v-for="tag in allTags" :key="tag" class="check-item">
                <input type="checkbox" v-model="selectedTags" :value="tag" />
                {{ tag }}
              </label>
              <p v-if="suggestError && allTags.length === 0" class="suggest-err">推荐失败，请手动输入</p>
            </div>
            <input
              v-model="newTagInput"
              placeholder="手动输入标签，Enter 追加"
              @keydown.enter.prevent="addManualTag"
              class="manual-input"
            />
          </div>

          <!-- 分类列 -->
          <div class="suggest-col">
            <div class="col-label">分类</div>
            <div v-if="suggestLoading" class="spinner">加载推荐中…</div>
            <div v-else>
              <label v-for="folder in allFolders" :key="folder" class="check-item">
                <input type="checkbox" v-model="selectedFolders" :value="folder" />
                {{ folder }}
              </label>
              <p v-if="suggestError && allFolders.length === 0" class="suggest-err">推荐失败，请手动输入</p>
            </div>
            <input
              v-model="newFolderInput"
              placeholder="手动输入分类，Enter 追加"
              @keydown.enter.prevent="addManualFolder"
              class="manual-input"
            />
          </div>
        </div>

        <p v-if="metaError" class="error-msg">❌ {{ metaError }}</p>

        <div class="confirm-actions">
          <button class="skip-btn" @click="$emit('close')">跳过</button>
          <button class="submit" @click="saveMeta" :disabled="metaSaving">
            {{ metaSaving ? '保存中…' : '确认并保存' }}
          </button>
        </div>
      </div>

      <!-- 正常填写面板 -->
      <template v-else>
        <div class="tabs">
          <button v-for="t in tabs" :key="t.id"
            :class="{ active: tab === t.id }" @click="tab = t.id">
            {{ t.label }}
          </button>
        </div>

        <!-- 进度条 -->
        <div v-if="phase === 'loading'" class="progress-wrap">
          <div class="progress-bar" :style="{ width: progress + '%' }"></div>
          <span class="progress-label">{{ progressLabel }}</span>
        </div>

        <!-- 粘贴文字 -->
        <div v-if="tab === 'paste'" class="tab-content">
          <input v-model="form.title" placeholder="标题" />
          <textarea v-model="form.content" placeholder="粘贴文字内容…" rows="6" />
          <p v-if="errorMsg" class="error-msg">❌ {{ errorMsg }}</p>
          <button class="submit" @click="submitPaste" :disabled="phase === 'loading'">
            {{ phase === 'loading' ? '保存中…' + elapsed : '保存' }}
          </button>
        </div>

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
          <p v-if="errorMsg" class="error-msg">❌ {{ errorMsg }}</p>
          <button class="submit" @click="submitFile" :disabled="phase === 'loading'">
            {{ phase === 'loading' ? '索引中…' + elapsed : '添加' }}
          </button>
        </div>

        <!-- 本地文件夹路径 -->
        <div v-if="tab === 'folder'" class="tab-content">
          <div class="path-row">
            <input v-model="form.path" placeholder="文件夹绝对路径，如 /home/user/notes/" />
            <button class="browse-btn" @click="browseFolder" :disabled="browsing">
              {{ browsing ? '选择中…' : '📂 浏览…' }}
            </button>
          </div>
          <p v-if="browseError" class="browse-error">{{ browseError }}</p>
          <p v-if="errorMsg" class="error-msg">❌ {{ errorMsg }}</p>
          <button class="submit" @click="submitFolder" :disabled="phase === 'loading'">
            {{ phase === 'loading' ? '扫描中…' + elapsed : '添加文件夹' }}
          </button>
          <p v-if="result" class="result">{{ result }}</p>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { api } from '../api'
import { useStore } from '../store'

const emit = defineEmits(['close'])
const store = useStore()
const tab = ref('paste')
const tabs = [
  { id: 'paste', label: '粘贴文字' },
  { id: 'file', label: '本地文件' },
  { id: 'folder', label: '文件夹' },
]
const form = ref({ title: '', content: '', path: '' })
const phase = ref('idle')   // 'idle' | 'loading' | 'confirming'
const result = ref('')
const errorMsg = ref('')
const browsing = ref(false)
const browseError = ref('')
const elapsed = ref('')
const progress = ref(0)
const progressLabel = ref('')

// 确认面板状态
const confirmedDocId = ref('')
const confirmedTitle = ref('')
const suggestLoading = ref(false)
const suggestError = ref(false)
const allTags = ref([])
const allFolders = ref([])
const selectedTags = ref([])
const selectedFolders = ref([])
const newTagInput = ref('')
const newFolderInput = ref('')
const metaError = ref('')
const metaSaving = ref(false)

let elapsedTimer = null
let elapsedSeconds = 0
let progressTimer = null

function formatTime(s) {
  const h = String(Math.floor(s / 3600)).padStart(2, '0')
  const m = String(Math.floor((s % 3600) / 60)).padStart(2, '0')
  const sec = String(s % 60).padStart(2, '0')
  return `${h}:${m}:${sec}`
}

function startTimer() {
  elapsedSeconds = 0
  elapsed.value = formatTime(0)
  clearInterval(elapsedTimer)
  elapsedTimer = setInterval(() => {
    elapsedSeconds++
    elapsed.value = formatTime(elapsedSeconds)
  }, 1000)
}

function stopTimer() {
  clearInterval(elapsedTimer)
  elapsed.value = ''
}

function startProgress(label) {
  progress.value = 0
  progressLabel.value = label
  clearInterval(progressTimer)
  progressTimer = setInterval(() => {
    if (progress.value < 90) progress.value = Math.min(90, progress.value + 1.5)
  }, 200)
}

function finishProgress() {
  clearInterval(progressTimer)
  progress.value = 100
  progressLabel.value = '完成'
  setTimeout(() => { progress.value = 0 }, 600)
}

function resetProgress() {
  clearInterval(progressTimer)
  progress.value = 0
}

// 入库成功后切换到确认面板，并异步加载推荐
async function enterConfirming(docId, title) {
  confirmedDocId.value = docId
  confirmedTitle.value = title
  allTags.value = []
  allFolders.value = []
  selectedTags.value = []
  selectedFolders.value = []
  suggestError.value = false
  metaError.value = ''
  phase.value = 'confirming'
  suggestLoading.value = true
  try {
    const res = await api.suggestMeta(docId)
    allTags.value = res.data.tags
    allFolders.value = res.data.folders
    selectedTags.value = [...res.data.tags]      // 默认全选
    selectedFolders.value = [...res.data.folders]
  } catch {
    suggestError.value = true
  } finally {
    suggestLoading.value = false
  }
}

function addManualTag() {
  const t = newTagInput.value.trim()
  if (t && !allTags.value.includes(t)) {
    allTags.value.push(t)
    selectedTags.value.push(t)
  }
  newTagInput.value = ''
}

function addManualFolder() {
  const f = newFolderInput.value.trim()
  if (f && !allFolders.value.includes(f)) {
    allFolders.value.push(f)
    selectedFolders.value.push(f)
  }
  newFolderInput.value = ''
}

async function saveMeta() {
  metaSaving.value = true
  metaError.value = ''
  try {
    await api.updateMeta(confirmedDocId.value, {
      add_tags: selectedTags.value,
      remove_tags: [],
      add_folders: selectedFolders.value,
      remove_folders: [],
    })
    await store.loadDocuments()
    emit('close')
  } catch (e) {
    metaError.value = e.response?.data?.detail || '保存失败，请重试'
  } finally {
    metaSaving.value = false
  }
}

async function submitPaste() {
  if (!form.value.title || !form.value.content) return
  phase.value = 'loading'
  errorMsg.value = ''
  startTimer()
  startProgress('保存中…')
  try {
    const res = await api.ingestPaste(form.value.title, form.value.content)
    stopTimer()
    finishProgress()
    store.indexStatus = 'indexing'
    await store.loadDocuments()
    setTimeout(() => { store.indexStatus = 'synced' }, 3000)
    await enterConfirming(res.data.id, form.value.title)
  } catch (e) {
    stopTimer()
    resetProgress()
    phase.value = 'idle'
    if (!e.response) {
      errorMsg.value = '无法连接后端，请确认后端已启动'
    } else {
      errorMsg.value = e.response?.data?.detail || '保存失败，请检查后端日志'
    }
  }
}

async function submitFile() {
  if (!form.value.path) return
  phase.value = 'loading'
  errorMsg.value = ''
  startTimer()
  startProgress('索引中…')
  try {
    const res = await api.ingestFilePath(form.value.path, form.value.title || null)
    stopTimer()
    finishProgress()
    store.indexStatus = 'indexing'
    await store.loadDocuments()
    setTimeout(() => { store.indexStatus = 'synced' }, 3000)
    const title = form.value.title || form.value.path.split('/').pop()
    await enterConfirming(res.data.id, title)
  } catch (e) {
    stopTimer()
    resetProgress()
    phase.value = 'idle'
    if (!e.response) {
      errorMsg.value = '无法连接后端，请确认后端已启动'
    } else {
      errorMsg.value = e.response?.data?.detail || '添加失败，请检查路径是否正确或格式是否支持'
    }
  }
}

async function submitFolder() {
  if (!form.value.path) return
  phase.value = 'loading'
  result.value = ''
  errorMsg.value = ''
  startTimer()
  startProgress('扫描中…')
  try {
    const res = await api.ingestFolderPath(form.value.path)
    stopTimer()
    finishProgress()
    result.value = `已添加 ${res.data.count} 个文档`
    store.indexStatus = 'indexing'
    await store.loadDocuments()
    setTimeout(() => { store.indexStatus = 'synced' }, 5000)
  } catch (e) {
    stopTimer()
    resetProgress()
    if (!e.response) {
      errorMsg.value = '无法连接后端，请确认后端已启动'
    } else {
      errorMsg.value = e.response?.data?.detail || '添加失败，请检查路径是否正确'
    }
  } finally {
    phase.value = 'idle'
  }
}

async function browseFile() {
  browsing.value = true
  browseError.value = ''
  try {
    const res = await api.browseFile()
    if (res.data.path) form.value.path = res.data.path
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
    if (res.data.path) form.value.path = res.data.path
  } catch (e) {
    const msg = e.response?.data?.detail
    if (msg) browseError.value = msg
  } finally {
    browsing.value = false
  }
}
</script>

<style scoped>
.modal-overlay {
  position: fixed; inset: 0; background: rgba(0,0,0,0.4);
  display: flex; align-items: center; justify-content: center; z-index: 100;
}
.modal {
  background: #fff; border-radius: 12px; padding: 24px;
  width: 520px; max-width: 90vw;
}
.modal h3 { margin-bottom: 16px; font-size: 16px; }
.tabs { display: flex; gap: 8px; margin-bottom: 16px; }
.tabs button {
  padding: 6px 14px; border: 1px solid #ddd; border-radius: 20px;
  cursor: pointer; background: #f5f5f5; font-size: 13px;
}
.tabs button.active { background: #3b82f6; color: #fff; border-color: #3b82f6; }
.progress-wrap {
  position: relative; height: 20px; background: #f0f0f0;
  border-radius: 10px; margin-bottom: 14px; overflow: hidden;
}
.progress-bar {
  height: 100%; background: #3b82f6;
  border-radius: 10px; transition: width 0.2s ease;
}
.progress-label {
  position: absolute; inset: 0; display: flex; align-items: center;
  justify-content: center; font-size: 11px; color: #fff; font-weight: 500;
}
.tab-content { display: flex; flex-direction: column; gap: 10px; }
.tab-content input, .tab-content textarea {
  padding: 8px 12px; border: 1px solid #ddd; border-radius: 6px;
  font-size: 14px; font-family: inherit;
}
.submit {
  padding: 8px 16px; background: #3b82f6; color: #fff;
  border: none; border-radius: 6px; cursor: pointer; font-size: 14px;
}
.submit:disabled { opacity: 0.6; cursor: not-allowed; }
.result { font-size: 13px; color: #16a34a; }
.path-row { display: flex; gap: 6px; }
.path-row input { flex: 1; }
.browse-btn {
  padding: 7px 12px; background: #f5f5f5; border: 1px solid #ddd;
  border-radius: 6px; cursor: pointer; font-size: 13px; white-space: nowrap;
}
.browse-btn:disabled { opacity: 0.6; cursor: not-allowed; }
.browse-btn:hover:not(:disabled) { background: #e8e8e8; }
.browse-error { font-size: 12px; color: #dc2626; }
.error-msg { font-size: 12px; color: #dc2626; margin: 0; }

/* 确认面板 */
.confirm-panel { display: flex; flex-direction: column; gap: 14px; }
.confirm-title { font-size: 14px; font-weight: 500; color: #16a34a; margin: 0; }
.suggest-cols { display: flex; gap: 16px; }
.suggest-col { flex: 1; display: flex; flex-direction: column; gap: 6px; }
.col-label { font-size: 12px; color: #888; font-weight: 500; }
.check-item {
  display: flex; align-items: center; gap: 6px;
  font-size: 13px; cursor: pointer; padding: 2px 0;
}
.spinner { font-size: 12px; color: #888; }
.suggest-err { font-size: 12px; color: #f59e0b; margin: 0; }
.manual-input {
  margin-top: 6px; padding: 5px 8px; border: 1px solid #ddd;
  border-radius: 6px; font-size: 13px; width: 100%; box-sizing: border-box;
}
.confirm-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 4px; }
.skip-btn {
  padding: 7px 16px; background: none; border: 1px solid #ddd;
  border-radius: 6px; cursor: pointer; font-size: 13px;
}
.skip-btn:hover { background: #f5f5f5; }
</style>
```

- [ ] **Step 2: 构建前端确认无编译错误**

```bash
cd frontend && npm run build
```

Expected: `✓ built in ...ms`，无报错

- [ ] **Step 3: 提交**

```bash
git add frontend/src/components/IngestModal.vue
git commit -m "feat: add confirming phase with AI suggest to IngestModal"
```

---

### Task 5: DocView 内联编辑标签和分类

**Files:**
- Modify: `frontend/src/components/DocView.vue`

- [ ] **Step 1: 完整重写 `frontend/src/components/DocView.vue`**

```vue
<!-- frontend/src/components/DocView.vue -->
<template>
  <div class="doc-view">
    <div v-if="!store.selectedDoc" class="empty">未选择文档</div>
    <div v-else class="doc-layout">
      <div class="doc-content">
        <div class="doc-header">
          <h2>{{ store.selectedDoc.title }}</h2>
          <button class="back-btn" @click="store.view = 'search'">← 返回</button>
        </div>
        <pre class="doc-body">{{ store.selectedDoc.source_path }}</pre>
      </div>
      <div class="doc-meta">
        <h4>元数据</h4>
        <div class="meta-item">
          <label>来源路径</label>
          <span>{{ store.selectedDoc.source_path }}</span>
        </div>

        <!-- 标签区 -->
        <div class="meta-item">
          <label>标签</label>
          <div class="tags">
            <span
              v-for="tag in localTags" :key="tag"
              class="tag tag-removable"
              @click="removeTag(tag)"
              title="点击删除"
            >{{ tag }} ×</span>
          </div>
          <div class="add-row">
            <input
              v-model="newTag"
              placeholder="输入标签，Enter 添加"
              class="add-input"
              @keydown.enter.prevent="addTag"
              @input="filterTagSuggestions"
            />
            <ul v-if="tagSuggestions.length" class="autocomplete">
              <li v-for="s in tagSuggestions" :key="s" @mousedown.prevent="selectTagSugg(s)">{{ s }}</li>
            </ul>
          </div>
          <p v-if="tagError" class="meta-err">{{ tagError }}</p>
        </div>

        <!-- 分类区 -->
        <div class="meta-item">
          <label>分类</label>
          <div class="tags">
            <span
              v-for="f in localFolders" :key="f"
              class="tag folder-tag tag-removable"
              @click="removeFolder(f)"
              title="点击删除"
            >{{ f }} ×</span>
          </div>
          <div class="add-row">
            <select v-model="selectedFolder" @change="addFolderFromSelect" class="add-select">
              <option value="">选择已有分类…</option>
              <option v-for="f in availableFolders" :key="f.id" :value="f.name">{{ f.name }}</option>
            </select>
          </div>
          <div class="add-row">
            <input
              v-model="newFolder"
              placeholder="输入新分类名，Enter 添加"
              class="add-input"
              @keydown.enter.prevent="addFolder"
            />
          </div>
          <p v-if="folderError" class="meta-err">{{ folderError }}</p>
        </div>

        <button class="delete-btn" @click="deleteDoc">删除文档</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, onMounted } from 'vue'
import { useStore } from '../store'
import { api } from '../api'

const store = useStore()

const localTags = ref([])
const localFolders = ref([])
const newTag = ref('')
const newFolder = ref('')
const selectedFolder = ref('')
const tagSuggestions = ref([])
const allTags = ref([])
const availableFolders = ref([])
const tagError = ref('')
const folderError = ref('')

watch(() => store.selectedDoc, (doc) => {
  if (doc) {
    localTags.value = [...(doc.tags || [])]
    localFolders.value = [...(doc.folders || [])]
    tagError.value = ''
    folderError.value = ''
    newTag.value = ''
    newFolder.value = ''
    selectedFolder.value = ''
    tagSuggestions.value = []
  }
}, { immediate: true })

onMounted(async () => {
  try {
    const [tagsRes, foldersRes] = await Promise.all([api.getTags(), api.getFolders()])
    allTags.value = tagsRes.data.map(t => t.name)
    availableFolders.value = flattenFolders(foldersRes.data)
  } catch {}
})

function flattenFolders(folders, result = []) {
  for (const f of folders) {
    result.push({ id: f.id, name: f.name })
    if (f.children?.length) flattenFolders(f.children, result)
  }
  return result
}

function filterTagSuggestions() {
  const q = newTag.value.trim().toLowerCase()
  if (!q) { tagSuggestions.value = []; return }
  tagSuggestions.value = allTags.value
    .filter(t => t.toLowerCase().includes(q) && !localTags.value.includes(t))
    .slice(0, 6)
}

function selectTagSugg(name) {
  newTag.value = name
  tagSuggestions.value = []
  addTag()
}

async function addTag() {
  const name = newTag.value.trim()
  if (!name || localTags.value.includes(name)) { newTag.value = ''; return }
  const prev = [...localTags.value]
  localTags.value.push(name)
  newTag.value = ''
  tagSuggestions.value = []
  try {
    await api.updateMeta(store.selectedDoc.id, { add_tags: [name], remove_tags: [], add_folders: [], remove_folders: [] })
    if (!allTags.value.includes(name)) allTags.value.push(name)
    tagError.value = ''
  } catch {
    localTags.value = prev
    tagError.value = '添加失败，请重试'
    setTimeout(() => { tagError.value = '' }, 2000)
  }
}

async function removeTag(name) {
  const prev = [...localTags.value]
  localTags.value = localTags.value.filter(t => t !== name)
  try {
    await api.updateMeta(store.selectedDoc.id, { add_tags: [], remove_tags: [name], add_folders: [], remove_folders: [] })
    tagError.value = ''
  } catch {
    localTags.value = prev
    tagError.value = '删除失败，请重试'
    setTimeout(() => { tagError.value = '' }, 2000)
  }
}

async function addFolderFromSelect() {
  const name = selectedFolder.value
  selectedFolder.value = ''
  if (!name || localFolders.value.includes(name)) return
  const prev = [...localFolders.value]
  localFolders.value.push(name)
  try {
    await api.updateMeta(store.selectedDoc.id, { add_tags: [], remove_tags: [], add_folders: [name], remove_folders: [] })
    folderError.value = ''
  } catch {
    localFolders.value = prev
    folderError.value = '添加分类失败，请重试'
    setTimeout(() => { folderError.value = '' }, 2000)
  }
}

async function addFolder() {
  const name = newFolder.value.trim()
  if (!name || localFolders.value.includes(name)) { newFolder.value = ''; return }
  const prev = [...localFolders.value]
  localFolders.value.push(name)
  newFolder.value = ''
  try {
    await api.updateMeta(store.selectedDoc.id, { add_tags: [], remove_tags: [], add_folders: [name], remove_folders: [] })
    // 刷新侧边栏分类列表
    await store.loadFolders()
    availableFolders.value = flattenFolders(store.folders)
    folderError.value = ''
  } catch {
    localFolders.value = prev
    folderError.value = '添加分类失败，请重试'
    setTimeout(() => { folderError.value = '' }, 2000)
  }
}

async function removeFolder(name) {
  const prev = [...localFolders.value]
  localFolders.value = localFolders.value.filter(f => f !== name)
  try {
    await api.updateMeta(store.selectedDoc.id, { add_tags: [], remove_tags: [], add_folders: [], remove_folders: [name] })
    folderError.value = ''
  } catch {
    localFolders.value = prev
    folderError.value = '删除分类失败，请重试'
    setTimeout(() => { folderError.value = '' }, 2000)
  }
}

async function deleteDoc() {
  if (!confirm('确认删除该文档？')) return
  await api.deleteDocument(store.selectedDoc.id)
  store.selectedDoc = null
  store.view = 'search'
  store.loadDocuments()
}
</script>

<style scoped>
.doc-view { height: 100%; }
.empty { color: #888; padding: 40px; text-align: center; }
.doc-layout { display: flex; gap: 16px; height: 100%; }
.doc-content { flex: 1; background: #fff; border-radius: 8px; padding: 20px; overflow-y: auto; }
.doc-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }
.doc-header h2 { font-size: 16px; }
.back-btn { padding: 5px 12px; border: 1px solid #ddd; border-radius: 6px; cursor: pointer; background: none; font-size: 13px; }
.doc-body { white-space: pre-wrap; font-size: 13px; line-height: 1.7; color: #444; font-family: inherit; }
.doc-meta { width: 220px; background: #fff; border-radius: 8px; padding: 16px; overflow-y: auto; }
.doc-meta h4 { font-size: 13px; color: #888; margin-bottom: 12px; }
.meta-item { margin-bottom: 14px; }
.meta-item label { display: block; font-size: 11px; color: #aaa; margin-bottom: 4px; }
.meta-item span { font-size: 13px; word-break: break-all; }
.tags { display: flex; flex-wrap: wrap; gap: 4px; margin-bottom: 6px; }
.tag { background: #f0f0f0; padding: 2px 8px; border-radius: 10px; font-size: 12px; }
.tag-removable { cursor: pointer; }
.tag-removable:hover { background: #fecaca; color: #dc2626; }
.folder-tag { background: #dbeafe; color: #1d4ed8; }
.folder-tag.tag-removable:hover { background: #fecaca; color: #dc2626; }
.add-row { position: relative; margin-top: 4px; }
.add-input {
  width: 100%; box-sizing: border-box;
  padding: 4px 8px; border: 1px solid #ddd;
  border-radius: 6px; font-size: 12px;
}
.add-select {
  width: 100%; padding: 4px 6px; border: 1px solid #ddd;
  border-radius: 6px; font-size: 12px; background: #fff;
}
.autocomplete {
  position: absolute; top: 100%; left: 0; right: 0;
  background: #fff; border: 1px solid #ddd; border-radius: 6px;
  list-style: none; padding: 0; margin: 2px 0 0; z-index: 10;
  box-shadow: 0 4px 12px rgba(0,0,0,0.1);
}
.autocomplete li {
  padding: 5px 10px; font-size: 12px; cursor: pointer;
}
.autocomplete li:hover { background: #f0f0f0; }
.meta-err { font-size: 11px; color: #dc2626; margin: 2px 0 0; }
.delete-btn {
  margin-top: 16px; width: 100%; padding: 7px;
  background: none; border: 1px solid #fca5a5; color: #dc2626;
  border-radius: 6px; cursor: pointer; font-size: 13px;
}
.delete-btn:hover { background: #fef2f2; }
</style>
```

- [ ] **Step 2: 构建前端确认无编译错误**

```bash
cd frontend && npm run build
```

Expected: `✓ built in ...ms`

- [ ] **Step 3: 提交**

```bash
git add frontend/src/components/DocView.vue
git commit -m "feat: inline tag and folder editing in DocView"
```

---

### Task 6: 全套测试验证

**Files:** 无修改，验证用

- [ ] **Step 1: 运行全部测试（排除 embedder）**

```bash
python3 -m pytest tests/ -v --ignore=tests/test_embedder.py
```

Expected: 全部 PASS，数量应包含：
- `test_llm.py`: 10 tests
- `test_routers_knowledge.py`: 11 tests
- 其他原有测试保持不变

- [ ] **Step 2: 若有失败，检查 `document_tags` 表是否存在**

`database.py` 中 `_init_db()` 需要包含 `document_tags` 表。检查：

```bash
python3 -c "
import sqlite3
conn = sqlite3.connect('data/knowledge.db')
print(conn.execute(\"SELECT name FROM sqlite_master WHERE type='table'\").fetchall())
"
```

若缺少 `document_tags` 表，在 `backend/database.py` 的 `executescript` 中追加：

```sql
CREATE TABLE IF NOT EXISTS document_tags (
    doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    tag_id TEXT NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (doc_id, tag_id)
);
```

- [ ] **Step 3: 重新运行确认全部通过**

```bash
python3 -m pytest tests/ -v --ignore=tests/test_embedder.py
```

- [ ] **Step 4: 提交（仅在 Step 2 有改动时）**

```bash
git add backend/database.py
git commit -m "fix: ensure document_tags table created in schema"
```
