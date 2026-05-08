# 文档自动分类与标签管理设计文档

**日期：** 2026-05-08
**项目：** knowledgeAI
**状态：** 待实现

---

## 1. 背景

现有系统支持文档入库，但标签和分类完全手动管理，DocView 只读显示、无法编辑。本次新增：
- 入库后 LLM 推荐标签/分类，用户确认后写库
- DocView 支持内联编辑标签和分类

---

## 2. 范围

**本次实现：**
- 后端：`POST /api/knowledge/{doc_id}/suggest`（推荐，不写库）
- 后端：`POST /api/knowledge/{doc_id}/meta`（批量写标签/分类）
- 后端：`LLMService.generate_folders()`（新方法）
- 前端：IngestModal 入库成功后展示确认面板（替换原内容区）
- 前端：DocView 右侧元数据栏内联编辑标签和分类

**不在范围：**
- 自动写库（推荐结果需用户确认）
- 文件夹批量操作（ingest_folder 入库多文件时不触发推荐）

---

## 3. 后端接口

### 3.1 `POST /api/knowledge/{doc_id}/suggest`

**逻辑：**
1. 从 `chunks` 表查该文档前 3000 字（按 rowid 排序拼接 content）
2. 若文档不存在 → 404
3. 调 `llm.generate_tags(content)` → `suggested_tags: list[str]`
4. 调 `llm.generate_folders(content)` → `suggested_folders: list[str]`
5. LLM 任一调用失败 → 对应列表返回 `[]`，不抛异常

**响应：**
```json
{"tags": ["单片机", "GD32", "ARM"], "folders": ["硬件文档", "MCU 参考"]}
```

### 3.2 `POST /api/knowledge/{doc_id}/meta`

**请求体（Pydantic）：**
```python
class MetaUpdate(BaseModel):
    add_tags: list[str] = []
    remove_tags: list[str] = []
    add_folders: list[str] = []
    remove_folders: list[str] = []
```

**逻辑：**
- `add_tags`：对每个标签名，查 `tags` 表是否存在（无则创建），再插入 `document_tags`（INSERT OR IGNORE）
- `remove_tags`：按名称查 tag_id，从 `document_tags` 删除该关联（不删 tags 表）
- `add_folders`：对每个分类名，查 `folders` 表是否存在（无则创建，parent_id=None），再插入 `document_folders`（INSERT OR IGNORE）
- `remove_folders`：按名称查 folder_id，从 `document_folders` 删除该关联（不删 folders 表）
- 文档不存在 → 404

**响应：** `{"ok": true}`

### 3.3 `LLMService.generate_folders(content: str) -> list[str]`

提示词：`"为以下文档推荐1-3个分类名称（如"技术文档"、"MCU参考"），只返回分类名称列表，用逗号分隔，不要其他内容：\n\n{content[:2000]}"`

解析逻辑与 `generate_tags()` 相同（按逗号分割、strip、过滤空）。失败返回 `[]`。

---

## 4. 前端 IngestModal 确认面板

### 4.1 状态机

```
idle → loading（提交中）→ confirming（入库成功，展示推荐）→ idle（确认/跳过后关闭）
                        → idle（入库失败，显示错误）
```

### 4.2 confirming 面板布局

```
✅ 已入库：{标题}

标签（可多选）                   分类（可多选）
☑ 单片机                        ☑ 硬件文档
☑ GD32                          □ MCU 参考
□ ARM Cortex-M4

手动添加标签（Enter 追加）       手动添加分类（Enter 追加）
[_______________]                [_______________]

              [跳过]   [确认并保存]
```

- 推荐接口加载时显示 spinner，加载完毕替换为 checkbox 列表
- 推荐失败：显示"推荐失败，请手动输入"，列表为空，手动输入框仍可用
- 手动输入的标签/分类在列表末尾以 `☑` 追加
- 多选：所有推荐项默认 `☑`；用户可逐个取消

### 4.3 触发时机

仅 `submitPaste()` 和 `submitFile()` 触发推荐面板。
`submitFolder()`（批量入库）**不触发**推荐面板，直接关闭。

### 4.4 确认保存逻辑

点「确认并保存」：
1. 收集所有 `☑` 的标签名和分类名（推荐 + 手动）
2. 调 `POST /api/knowledge/{docId}/meta`，`add_tags=[...]`，`add_folders=[...]`
3. 成功 → `emit('close')`；失败 → 面板内显示红色错误，不关闭

---

## 5. 前端 DocView 内联编辑

### 5.1 标签区

- 现有标签：`tag × ` 胶囊，点 `×` → 调 `/meta` `remove_tags:[name]`，乐观更新（先从 UI 删，失败则恢复）
- 下方「＋ 添加标签」输入框，输入时显示 autocomplete 下拉（过滤 `GET /api/tags` 全量标签）
- 选中或 Enter 确认 → 调 `/meta` `add_tags:[name]`，乐观更新

### 5.2 分类区

- 现有分类：`folder × ` 胶囊，点 `×` → 调 `/meta` `remove_folders:[name]`，乐观更新
- 下方下拉选择器（`<select>`）列出所有已有分类（`GET /api/folders` 展开递归），选中即调 `/meta` `add_folders:[name]`
- 同时保留手动输入框：输入新分类名 → Enter → 调 `/meta` `add_folders:[name]`（后端自动创建）

### 5.3 操作反馈

- 每次操作实时保存，无需「保存」按钮
- 成功：静默（标签/分类列表刷新）
- 失败：显示红色短暂提示（2s），UI 回滚

---

## 6. 数据流

```
用户提交文件
    ↓
POST /api/knowledge/file-path → {id: "doc-uuid"}
    ↓
IngestModal 切换到 confirming 面板（loading spinner）
    ↓
POST /api/knowledge/doc-uuid/suggest
    ↓
展示推荐结果（checkbox 多选）
    ↓
用户调整选择 → 点「确认并保存」
    ↓
POST /api/knowledge/doc-uuid/meta {add_tags:[...], add_folders:[...]}
    ↓
emit('close')，store.loadDocuments()
```

---

## 7. 错误处理

| 场景 | 处理 |
|------|------|
| `suggest` LLM 失败 | 返回空列表，前端显示"推荐失败，请手动输入" |
| `suggest` 文档不存在 | 404，前端跳过确认面板直接关闭 |
| `meta` 写库失败 | 面板内红色提示，不关闭，可重试 |
| DocView 删标签/分类失败 | 2s 红色提示 + UI 回滚 |
| DocView 添加标签/分类失败 | 2s 红色提示，输入框内容保留 |

---

## 8. 测试计划

| 文件 | 测试用例 |
|------|---------|
| `tests/test_routers_knowledge.py` | `suggest` 返回推荐（mock LLM） |
| `tests/test_routers_knowledge.py` | `suggest` LLM 失败返回空列表 |
| `tests/test_routers_knowledge.py` | `suggest` 文档不存在返回 404 |
| `tests/test_routers_knowledge.py` | `meta` 添加标签（已有 / 新建） |
| `tests/test_routers_knowledge.py` | `meta` 删除标签关联 |
| `tests/test_routers_knowledge.py` | `meta` 添加分类（已有 / 新建） |
| `tests/test_routers_knowledge.py` | `meta` 删除分类关联 |
| `tests/test_llm.py` | `generate_folders` anthropic 分支 |
| `tests/test_llm.py` | `generate_folders` openai 分支 |
