# 浏览器插件 设计文档

**日期：** 2026-05-07
**项目：** knowledgeAI
**状态：** 待实现

---

## 1. 概述

Chrome/Edge Manifest V3 浏览器插件，允许用户将当前网页内容一键保存到本地知识库。插件通过 Readability.js 提取网页正文，由 popup 直接调用后端 API（`http://localhost:8000`）完成保存。

---

## 2. 文件结构

```
browser_extension/
├── manifest.json          # Manifest V3 配置
├── popup.html             # 弹出页面 HTML
├── popup.js               # 弹出页面逻辑
├── content.js             # 注入页面脚本，提取正文
└── lib/
    └── Readability.js     # Mozilla Readability 本地副本
```

---

## 3. 架构与数据流

```
用户点击插件图标
    ↓
popup.html 打开
    ↓
popup.js 向当前 tab 发送 {action: "extract"}
    ↓
content.js 用 Readability 解析页面 DOM
    ↓
返回 {title, content} 给 popup
    ↓
popup 展示：可编辑标题、正文摘要（前 300 字）、分类下拉
同时调用 GET /api/folders 填充分类下拉
    ↓
用户选择分类，点击"保存"
    ↓
popup.js POST /api/knowledge/web {title, content, folder_id}
    ↓
后端保存到 data/uploads/，返回成功
    ↓
popup 显示 ✅ 保存成功
```

---

## 4. manifest.json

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

---

## 5. content.js

监听 `chrome.runtime.onMessage`，收到 `{action: "extract"}` 时：
1. 克隆当前 DOM：`document.cloneNode(true)`
2. 用 Readability 解析：`new Readability(doc).parse()`
3. 返回 `{title: result.title, content: result.textContent}`
4. 若 Readability 解析失败（返回 null），降级返回 `{title: document.title, content: document.body.innerText}`

---

## 6. popup.html

简洁弹出页面，宽 360px，包含：
- 顶部标题栏："🧠 KnowledgeAI"
- 标题输入框（可编辑，预填 content.js 返回的 title）
- 正文预览区（前 300 字，只读，灰色背景）
- 分类下拉框（选项来自 GET /api/folders，第一项为"不分类"）
- "保存到知识库"按钮
- 状态提示区（成功/错误消息）

---

## 7. popup.js

**初始化（DOMContentLoaded）：**
1. 获取当前活跃 tab
2. 向 tab 发送 `{action: "extract"}` 获取 `{title, content}`
3. 填入标题输入框和正文预览
4. 调用 `fetch('http://localhost:8000/api/folders')` 获取分类列表，填充下拉框
5. 若后端不可达，显示警告（但不阻止继续操作）

**保存按钮点击：**
1. 读取标题、content（完整正文，非截断预览）、folder_id
2. `POST http://localhost:8000/api/knowledge/web` with `{title, content, folder_id}`
3. 成功：显示"✅ 已保存"，2 秒后关闭 popup
4. 失败：显示"❌ 保存失败，请确认后端已启动"

---

## 8. 后端改动（backend/main.py）

在现有 CORS 配置中，将 `allow_origins` 改为同时允许 `http://localhost` 和 Chrome 扩展来源：

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost", "http://localhost:8000", "http://127.0.0.1:8000"],
    allow_origin_regex=r"chrome-extension://.*",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

---

## 9. Readability.js 获取

从 Mozilla 官方 GitHub releases 下载 `Readability.js`，保存到 `browser_extension/lib/Readability.js`。

---

## 10. 安装方式

1. 打开 Chrome/Edge，进入 `chrome://extensions/`
2. 开启"开发者模式"
3. 点击"加载已解压的扩展程序"，选择 `browser_extension/` 目录

---

## 11. 不在范围内

- 插件自动检测后端是否在线（后端不在线时点击保存才报错）
- 选择多个分类
- 查看/搜索知识库内容（仅保存功能）
- 打包为 .crx 发布到 Chrome Web Store
