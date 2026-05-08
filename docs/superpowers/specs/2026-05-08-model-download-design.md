# 模型检测与自动下载 — 设计规格

**日期：** 2026-05-08
**状态：** 已批准

---

## 概述

用户启动应用时，若嵌入模型（BAAI/bge-m3）不存在，前端显示提示弹窗，用户点击确认后自动下载模型，前端和终端均显示下载进度，完成后自动重启服务。

---

## 两阶段启动架构

### Phase 1 — 轻量启动（模型缺失时）

`create_app()` 在实例化 `Embedder()` 之前先调用 `check_model_ready()` 检查模型完整性。

若模型缺失：
- 跳过 `Embedder`、`VectorStore`、`IngestService`、`LLMService` 的初始化
- 只注册 `model_router`（`/api/model/*`）和静态文件
- 后端保持运行，等待用户触发下载

### Phase 2 — 完整启动（模型就绪后）

下载完成后：
- 后端以退出码 `42` 退出
- 外部重启机制（启动脚本/PyInstaller wrapper）检测到退出码 42，重新拉起进程
- 重启后模型已存在，走正常完整初始化流程

---

## 模型完整性检查

函数 `check_model_ready(model_dir: str) -> bool`，位于 `backend/services/embedder.py`。

判断条件（全部满足才算就绪）：
- `{model_dir}/models--BAAI--bge-m3/` 目录存在
- 存在 `config.json`
- 存在 `tokenizer_config.json`
- 存在至少一个 `.safetensors` 文件

---

## 后端接口

新文件：`backend/routers/model.py`，工厂函数 `make_model_router()`。

### GET /api/model/status

响应：
```json
{
  "ready": false,
  "downloading": false,
  "model": "BAAI/bge-m3",
  "path": "data/models"
}
```

### POST /api/model/download

触发后台线程下载，立即返回：
```json
{ "started": true }
```
若已在下载中：
```json
{ "started": false, "reason": "already_running" }
```

### GET /api/model/progress（SSE）

持续推送进度事件：
```json
{ "status": "downloading", "file": "model.safetensors", "downloaded_mb": 234, "total_mb": 1100, "percent": 21 }
```
完成：
```json
{ "status": "done" }
```
出错：
```json
{ "status": "error", "message": "Connection timeout" }
```

---

## 下载实现

使用 `huggingface_hub.snapshot_download()`，支持断点续传。

下载线程维护全局状态 `_download_state`：
```python
{
    "running": bool,
    "current_file": str,
    "downloaded_mb": float,
    "total_mb": float,
    "percent": int,
    "status": "idle" | "downloading" | "done" | "error",
    "error": str | None
}
```

终端进度：使用 `tqdm` 包装 huggingface_hub 的下载回调，每个文件独立进度条。

---

## 前端设计

### 启动检测（App.vue）

挂载时调用 `GET /api/model/status`：
- `ready: true` → 正常进入应用
- `ready: false, downloading: false` → 显示"需要下载模型"弹窗
- `ready: false, downloading: true` → 直接显示进度界面（恢复中断的下载）

### 弹窗内容（ModelDownloadModal.vue，新组件）

**未下载状态：**
- 标题：「需要安装 AI 模型」
- 说明：「首次使用需要下载约 1.1GB 的嵌入模型（BAAI/bge-m3），下载完成后应用将自动重启。」
- 按钮：「开始下载」

**下载中状态：**
- 当前文件名
- 进度条（percent）
- 已下载 MB / 总 MB

**完成状态：**
- 「下载完成，正在重启服务…」
- 3 秒后自动 `window.location.reload()`

**错误状态：**
- 错误信息
- 「重试」按钮

### SSE 连接

用户点击「开始下载」后：
1. 调用 `POST /api/model/download`
2. 用 `EventSource` 连接 `/api/model/progress`
3. 根据收到的事件更新界面状态

---

## 重启机制

### 源码运行（python3 -m backend.main）

`main.py` 的 `__main__` 块改为循环：
```python
while True:
    result = subprocess.run([sys.executable, "-m", "backend.main", "--child"], ...)
    if result.returncode != 42:
        break
```
子进程下载完成后 `sys.exit(42)`，父进程检测到后重新拉起。

### 打包运行（PyInstaller）

`启动.sh` 改为：
```bash
while true; do
    ./knowledgeAI
    [ $? -ne 42 ] && break
done
```
Windows 同理用 `.bat` 实现。

---

## 文件变更列表

| 文件 | 变更类型 | 说明 |
|------|----------|------|
| `backend/services/embedder.py` | 修改 | 新增 `check_model_ready()` |
| `backend/routers/model.py` | 新增 | model router，含 status/download/progress |
| `backend/main.py` | 修改 | Phase 1/2 启动逻辑，`--child` 参数，退出码 42 |
| `frontend/src/components/ModelDownloadModal.vue` | 新增 | 下载弹窗组件 |
| `frontend/src/App.vue` | 修改 | 挂载时检测模型状态 |
| `build_all.py` | 修改 | 组装时生成支持重启的启动脚本 |

---

## 不在本次范围内

- 支持更换嵌入模型（只处理 bge-m3）
- 下载速度限制
- 代理设置界面（用户可手动设置环境变量 `HTTPS_PROXY`）
