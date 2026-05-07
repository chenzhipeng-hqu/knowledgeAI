# 文件浏览器功能 设计文档

**日期：** 2026-05-07
**项目：** knowledgeAI
**状态：** 待实现

---

## 1. 概述

在录入弹窗的「本地文件」和「文件夹」tab 中，增加「📂 浏览…」按钮。点击后后端通过 `tkinter.filedialog` 弹出系统原生文件/目录选择框，将所选路径返回给前端并填入路径输入框，后续走现有的路径索引流程，文件内容完全不经过浏览器。

适用环境：本地桌面（有 GUI 图形界面）。

---

## 2. 不在范围内

- 拖拽上传文件内容
- 远程/无头服务器环境支持
- 替换现有手动路径输入框（保留并存）

---

## 3. 后端：browse 路由

### 新增文件

`backend/routers/browse.py`

### 接口

**`POST /api/browse/file`**

- 在独立线程中运行 `tkinter.filedialog.askopenfilename()`
- `filetypes` 预设为支持格式：
  ```
  [
    ("支持的文件", "*.pdf *.docx *.doc *.xlsx *.xls *.csv *.md *.txt *.html *.htm *.jpg *.jpeg *.png *.webp *.bmp *.tiff"),
    ("所有文件", "*.*")
  ]
  ```
- 返回 `{"path": "/absolute/path/to/file.pdf"}`，用户取消时返回 `{"path": ""}`
- 若 tkinter 不可用（无 GUI 环境），返回 HTTP 503 + `{"detail": "GUI 不可用，请手动输入路径"}`

**`POST /api/browse/folder`**

- 在独立线程中运行 `tkinter.filedialog.askdirectory()`
- 返回 `{"path": "/absolute/path/to/folder"}`，用户取消时返回 `{"path": ""}`
- 同上，tkinter 不可用时返回 HTTP 503

### 线程安全

tkinter 需要在主线程运行（部分平台限制）。使用 `threading.Event` + 主线程调用模式：在接口被调用时，将 tkinter 调用提交到主线程队列，通过事件等待结果返回，超时 30 秒。

> 简化方案（Linux 桌面通常没有主线程限制）：直接在接收请求的协程中通过 `asyncio.to_thread()` 运行 tkinter，若失败再降级报错。

实际实现使用简化方案：`asyncio.to_thread(lambda: tkinter_call())`。

### 注册

`backend/main.py` 的 `create_app()` 中加入：

```python
from backend.routers.browse import make_browse_router
app.include_router(make_browse_router())
```

---

## 4. 前端改动

### api.js

新增两个方法：

```javascript
browseFile: () => http.post('/browse/file'),
browseFolder: () => http.post('/browse/folder'),
```

### IngestModal.vue

**本地文件 tab** — 在路径输入框行前加「📂 浏览…」按钮：

```
[ 📂 浏览… ]  [ 文件绝对路径输入框                    ]
[ 标题（可选）输入框                                   ]
[ 添加 按钮 ]
```

- 点击「浏览…」→ 调用 `api.browseFile()` → 把返回的 `path` 填入 `form.path`
- 浏览按钮 loading 状态：调用期间显示「选择中…」并禁用
- 若返回 path 为空（用户取消），保持输入框原值不变
- 若后端返回 503（无 GUI），显示提示「无法打开文件选择框，请手动输入路径」

**文件夹 tab** — 同上，调用 `api.browseFolder()`。

---

## 5. 数据流

```
用户点击「📂 浏览…」
    ↓
前端 POST /api/browse/file（或 /folder）
    ↓
后端 asyncio.to_thread → tkinter.filedialog.askopenfilename()
    ↓
系统原生文件选择框弹出（阻塞等待用户选择）
    ↓
用户选择文件，返回路径字符串
    ↓
后端返回 {"path": "/absolute/path/to/file.pdf"}
    ↓
前端填入路径输入框
    ↓
用户点击「添加」→ 走现有 POST /api/knowledge/file-path 流程
```

---

## 6. 错误处理

| 情况 | 后端行为 | 前端展示 |
|------|----------|----------|
| 用户取消选择 | 返回 `{"path": ""}` | 路径输入框不变，无提示 |
| tkinter 不可用 | HTTP 503 | 输入框下方显示提示文字 |
| 超时（30s 无响应） | HTTP 504 | 提示「选择超时，请重试」 |
