# Browser Extension Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现 Chrome/Edge Manifest V3 浏览器插件，允许用户将当前网页内容一键保存到本地知识库。

**Architecture:** popup.js 直接调用 `http://localhost:8000` 后端 API；content.js 注入页面使用 Readability.js 提取正文并通过 `chrome.tabs.sendMessage` 传回 popup；后端 main.py 增加 CORS 规则允许 `chrome-extension://` 来源。

**Tech Stack:** Manifest V3, Vanilla JS, Mozilla Readability.js, FastAPI CORSMiddleware

---

## 文件结构

```
browser_extension/
├── manifest.json          # Manifest V3 配置
├── popup.html             # 弹出页面 HTML
├── popup.js               # 弹出页面逻辑
├── content.js             # 注入脚本，Readability 提取正文
└── lib/
    └── Readability.js     # Mozilla Readability 本地副本
```

后端修改：
- `backend/main.py` — 增加 CORS 配置允许 chrome-extension 来源

---

## Task 1: 获取 Readability.js 并创建 manifest.json

**Files:**
- Create: `browser_extension/lib/Readability.js`
- Create: `browser_extension/manifest.json`

- [ ] **Step 1: 下载 Readability.js**

```bash
mkdir -p browser_extension/lib
curl -o browser_extension/lib/Readability.js \
  https://raw.githubusercontent.com/mozilla/readability/main/Readability.js
```

验证：`wc -l browser_extension/lib/Readability.js` 应输出 1000+ 行

- [ ] **Step 2: 创建 manifest.json**

```json
{
  "manifest_version": 3,
  "name": "KnowledgeAI",
  "version": "1.0.0",
  "description": "将当前网页保存到本地知识库",
  "permissions": ["activeTab", "scripting"],
  "host_permissions": ["http://localhost:8000/*"],
  "action": {
    "default_popup": "popup.html",
    "default_title": "保存到知识库"
  },
  "content_scripts": [
    {
      "matches": ["http://*/*", "https://*/*"],
      "js": ["lib/Readability.js", "content.js"],
      "run_at": "document_idle"
    }
  ]
}
```

- [ ] **Step 3: Commit**

```bash
git add browser_extension/
git commit -m "feat: add browser extension scaffold with Readability.js"
```

---

## Task 2: content.js — 网页正文提取

**Files:**
- Create: `browser_extension/content.js`

- [ ] **Step 1: 创建 content.js**

```javascript
// browser_extension/content.js
chrome.runtime.onMessage.addListener(function (request, sender, sendResponse) {
  if (request.action !== 'extract') return

  try {
    const doc = document.cloneNode(true)
    const reader = new Readability(doc)
    const article = reader.parse()

    if (article) {
      sendResponse({ title: article.title, content: article.textContent })
    } else {
      sendResponse({ title: document.title, content: document.body.innerText })
    }
  } catch (e) {
    sendResponse({ title: document.title, content: document.body.innerText })
  }

  return true
})
```

- [ ] **Step 2: Commit**

```bash
git add browser_extension/content.js
git commit -m "feat: add content script for page text extraction with Readability"
```

---

## Task 3: popup.html — 弹出页面结构

**Files:**
- Create: `browser_extension/popup.html`

- [ ] **Step 1: 创建 popup.html**

```html
<!DOCTYPE html>
<html lang="zh">
<head>
  <meta charset="UTF-8" />
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { width: 360px; font-family: system-ui, sans-serif; background: #f9f9f9; color: #222; }
    .header { background: #fff; border-bottom: 1px solid #e5e5e5; padding: 12px 16px; font-size: 15px; font-weight: 600; }
    .body { padding: 14px 16px; display: flex; flex-direction: column; gap: 10px; }
    label { font-size: 12px; color: #888; display: block; margin-bottom: 3px; }
    input[type="text"] {
      width: 100%; padding: 7px 10px; border: 1px solid #ddd;
      border-radius: 6px; font-size: 13px; font-family: inherit;
    }
    .preview {
      width: 100%; padding: 7px 10px; background: #f3f4f6; border: 1px solid #e5e5e5;
      border-radius: 6px; font-size: 12px; color: #555; line-height: 1.5;
      max-height: 90px; overflow: hidden; white-space: pre-wrap;
    }
    select {
      width: 100%; padding: 7px 10px; border: 1px solid #ddd;
      border-radius: 6px; font-size: 13px; background: #fff;
    }
    .save-btn {
      width: 100%; padding: 9px; background: #3b82f6; color: #fff;
      border: none; border-radius: 6px; cursor: pointer; font-size: 14px;
    }
    .save-btn:disabled { opacity: 0.5; cursor: not-allowed; }
    .save-btn:hover:not(:disabled) { background: #2563eb; }
    .status { font-size: 12px; text-align: center; min-height: 18px; }
    .status.ok { color: #16a34a; }
    .status.err { color: #dc2626; }
  </style>
</head>
<body>
  <div class="header">🧠 KnowledgeAI</div>
  <div class="body">
    <div>
      <label>标题</label>
      <input type="text" id="title" placeholder="网页标题" />
    </div>
    <div>
      <label>内容预览</label>
      <div class="preview" id="preview">加载中…</div>
    </div>
    <div>
      <label>保存到分类</label>
      <select id="folder">
        <option value="">不分类</option>
      </select>
    </div>
    <button class="save-btn" id="saveBtn" disabled>保存到知识库</button>
    <div class="status" id="status"></div>
  </div>
  <script src="popup.js"></script>
</body>
</html>
```

- [ ] **Step 2: Commit**

```bash
git add browser_extension/popup.html
git commit -m "feat: add popup HTML layout"
```

---

## Task 4: popup.js — 弹出页面逻辑

**Files:**
- Create: `browser_extension/popup.js`

- [ ] **Step 1: 创建 popup.js**

```javascript
// browser_extension/popup.js
const API_BASE = 'http://localhost:8000/api'

let fullContent = ''

document.addEventListener('DOMContentLoaded', async () => {
  // 获取当前 tab 并提取正文
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true })

  chrome.tabs.sendMessage(tab.id, { action: 'extract' }, (response) => {
    if (chrome.runtime.lastError || !response) {
      document.getElementById('preview').textContent = '无法提取页面内容'
      document.getElementById('title').value = tab.title || ''
      document.getElementById('saveBtn').disabled = false
      return
    }
    document.getElementById('title').value = response.title || tab.title || ''
    fullContent = response.content || ''
    document.getElementById('preview').textContent = fullContent.slice(0, 300)
    document.getElementById('saveBtn').disabled = false
  })

  // 加载分类列表
  try {
    const res = await fetch(`${API_BASE}/folders`)
    if (res.ok) {
      const folders = await res.json()
      const select = document.getElementById('folder')
      flattenFolders(folders, 0).forEach(({ id, label }) => {
        const opt = document.createElement('option')
        opt.value = id
        opt.textContent = label
        select.appendChild(opt)
      })
    }
  } catch (_) {
    // 后端不可达时分类下拉只有"不分类"，不阻止保存
  }

  document.getElementById('saveBtn').addEventListener('click', saveToKnowledge)
})

function flattenFolders(folders, depth) {
  const result = []
  for (const f of folders) {
    result.push({ id: f.id, label: '　'.repeat(depth) + f.name })
    if (f.children && f.children.length) {
      result.push(...flattenFolders(f.children, depth + 1))
    }
  }
  return result
}

async function saveToKnowledge() {
  const title = document.getElementById('title').value.trim()
  const folder_id = document.getElementById('folder').value || null
  const status = document.getElementById('status')
  const btn = document.getElementById('saveBtn')

  if (!title) {
    status.textContent = '请填写标题'
    status.className = 'status err'
    return
  }

  btn.disabled = true
  status.textContent = '保存中…'
  status.className = 'status'

  try {
    const res = await fetch(`${API_BASE}/knowledge/web`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title, content: fullContent, folder_id })
    })
    if (res.ok) {
      status.textContent = '✅ 已保存'
      status.className = 'status ok'
      setTimeout(() => window.close(), 2000)
    } else {
      const err = await res.json().catch(() => ({}))
      status.textContent = `❌ 保存失败：${err.detail || res.status}`
      status.className = 'status err'
      btn.disabled = false
    }
  } catch (_) {
    status.textContent = '❌ 无法连接后端，请确认知识库已启动'
    status.className = 'status err'
    btn.disabled = false
  }
}
```

- [ ] **Step 2: Commit**

```bash
git add browser_extension/popup.js
git commit -m "feat: add popup logic for page extraction and knowledge saving"
```

---

## Task 5: 后端 CORS 配置

**Files:**
- Modify: `backend/main.py`

当前 `main.py` 的 `create_app` 函数没有 CORS 中间件。需要添加。

- [ ] **Step 1: 修改 backend/main.py**

在文件顶部 imports 中加入：

```python
from fastapi.middleware.cors import CORSMiddleware
```

在 `create_app` 函数中，`app = FastAPI(title="KnowledgeAI")` 的下一行加入：

```python
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost", "http://localhost:8000", "http://127.0.0.1:8000"],
        allow_origin_regex=r"chrome-extension://.*",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
```

完整修改后的 `create_app` 函数开头应为：

```python
def create_app(db_path: str = "data/knowledge.db", config_path: str = "config.ini") -> FastAPI:
    app = FastAPI(title="KnowledgeAI")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost", "http://localhost:8000", "http://127.0.0.1:8000"],
        allow_origin_regex=r"chrome-extension://.*",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    settings = Settings(config_path)
    # ... 其余代码不变
```

- [ ] **Step 2: 运行测试确认不受影响**

```bash
python3 -m pytest tests/ -v --tb=short 2>&1 | tail -5
```

期望：38 passed

- [ ] **Step 3: Commit**

```bash
git add backend/main.py
git commit -m "feat: add CORS middleware allowing chrome-extension origins"
```

---

## Task 6: 安装验证说明（README 片段）

**Files:**
- Create: `browser_extension/README.md`

- [ ] **Step 1: 创建 README.md**

```markdown
# KnowledgeAI 浏览器插件

将当前网页保存到本地 KnowledgeAI 知识库。

## 安装

1. 确保 KnowledgeAI 后端已启动（`python -m backend.main`，运行在 `http://localhost:8000`）
2. 打开 Chrome 或 Edge，访问 `chrome://extensions/`
3. 开启右上角「开发者模式」
4. 点击「加载已解压的扩展程序」，选择本目录（`browser_extension/`）
5. 插件图标出现在工具栏后即可使用

## 使用

1. 访问任意网页
2. 点击工具栏中的 🧠 图标
3. 确认标题，选择分类（可选），点击「保存到知识库」
4. 显示 ✅ 后自动关闭
```

- [ ] **Step 2: Commit**

```bash
git add browser_extension/README.md
git commit -m "docs: add browser extension installation README"
```

---

## 最终验证

- [ ] 在 Chrome 加载插件：`chrome://extensions/` → 开发者模式 → 加载已解压
- [ ] 启动后端：`python -m backend.main`
- [ ] 访问任意网页，点击插件图标，确认标题和正文预览正确显示
- [ ] 选择分类（或不分类），点击保存，确认显示 ✅
- [ ] 在知识库前端搜索刚保存的内容，确认可检索到
