# 个人知识库系统 设计文档

**日期：** 2026-05-06
**项目：** knowledgeAI
**状态：** 待实现

---

## 1. 项目概述

个人本地知识库系统，支持多种格式文档录入、语义搜索、虚拟分类管理，以及基于知识库内容的 AI 对话。单用户本地部署，数据完全私有。

---

## 2. 技术栈

| 层次 | 技术 |
|---|---|
| 后端 | Python 3.11+ / FastAPI |
| 前端 | Vue 3 + Vite |
| 向量存储 | SQLite + sqlite-vec |
| 嵌入模型 | bge-m3（固定，本地运行） |
| LLM 接口 | openai SDK（兼容三种模式） |
| 文档解析 | pdfplumber / python-docx / textract / openpyxl / BeautifulSoup |
| OCR | pytesseract（降级方案） |
| 浏览器插件 | Chrome / Edge（Manifest V3） |

---

## 3. 项目结构

```
knowledgeAI/
├── backend/
│   ├── main.py                  # FastAPI 入口，挂载所有路由
│   ├── config.py                # 读取 config.ini，提供全局配置对象
│   ├── routers/
│   │   ├── knowledge.py         # 文档增删查接口
│   │   ├── search.py            # 搜索接口（关键词 + 语义）
│   │   ├── chat.py              # AI 对话接口（流式）
│   │   └── folders.py           # 虚拟分类管理接口
│   ├── services/
│   │   ├── embedder.py          # bge-m3 向量嵌入
│   │   ├── vectorstore.py       # SQLite + sqlite-vec 操作
│   │   ├── llm.py               # LLM 统一接口（切换三种模式）
│   │   ├── ingest.py            # 文档解析与索引入口
│   │   ├── file_watcher.py      # 文件夹监听服务
│   │   └── ocr.py               # OCR 处理（pytesseract）
│   └── models/                  # Pydantic 数据模型
├── frontend/                    # Vue 3 项目
│   ├── src/
│   │   ├── components/
│   │   │   ├── Sidebar.vue      # 侧边栏（分类树 + 搜索框）
│   │   │   ├── FolderTree.vue   # 虚拟分类树组件
│   │   │   ├── SearchResult.vue # 搜索结果卡片
│   │   │   ├── DocViewer.vue    # 文档详情页
│   │   │   ├── ChatView.vue     # AI 对话页
│   │   │   └── Settings.vue     # 设置页
│   │   └── main.js
├── browser_extension/           # Chrome/Edge 插件（Manifest V3）
│   ├── manifest.json
│   ├── popup.html
│   └── content.js
├── data/
│   ├── knowledge.db             # SQLite 数据库（含向量）
│   └── uploads/                 # 仅存储网页抓取内容和粘贴文字
└── config.ini                   # 全局配置
```

---

## 4. 配置文件 config.ini

```ini
[llm]
# 模式：ollama / lmstudio / api
mode = ollama
# Ollama 配置
ollama_base_url = http://localhost:11434
ollama_model = llama3
# LM Studio 配置
lmstudio_base_url = http://localhost:1234/v1
lmstudio_model = local-model
# 云端 API 配置
api_base_url = https://api.anthropic.com
api_key =
api_model = claude-sonnet-4-6

[vision]
# 图片解析：视觉模型超时时间（秒），超时则降级到 OCR
vision_timeout = 10

[embedding]
# 嵌入模型固定为 bge-m3，无需配置
# 切片参数
chunk_size = 512
chunk_overlap = 64

[search]
# 语义检索返回 Top-K 片段
top_k = 5

[watcher]
# 文件夹监听模式：auto / manual
mode = auto
# 自动检测间隔（秒）
interval = 60

[general]
use_langchain = false
```

---

## 5. 数据库设计（SQLite）

### documents 表
| 字段 | 类型 | 说明 |
|---|---|---|
| id | TEXT PK | UUID |
| title | TEXT | 文档标题 |
| source_path | TEXT | 原始路径（本地文件/web/paste） |
| file_hash | TEXT | 文件内容哈希，用于变更检测 |

### chunks 表
| 字段 | 类型 | 说明 |
|---|---|---|
| id | TEXT PK | UUID |
| doc_id | TEXT FK | 关联文档 |
| content | TEXT | 文本片段 |
| embedding | BLOB | bge-m3 向量 |

### folders 表（虚拟分类）
| 字段 | 类型 | 说明 |
|---|---|---|
| id | TEXT PK | UUID |
| name | TEXT | 分类名称 |
| parent_id | TEXT | 父分类 ID（NULL 为根节点） |

### document_folders 表（文档-分类多对多）
| 字段 | 类型 | 说明 |
|---|---|---|
| doc_id | TEXT FK | 文档 ID |
| folder_id | TEXT FK | 分类 ID |

### tags 表
| 字段 | 类型 | 说明 |
|---|---|---|
| id | TEXT PK | UUID |
| name | TEXT | 标签名称 |

### document_tags 表（文档-标签多对多）
| 字段 | 类型 | 说明 |
|---|---|---|
| doc_id | TEXT FK | 文档 ID |
| tag_id | TEXT FK | 标签 ID |

标签支持录入时 LLM 自动生成，也可手动添加。

### meta 表（全局配置）
| 字段 | 类型 | 说明 |
|---|---|---|
| key | TEXT PK | 配置项名称 |
| value | TEXT | 配置项值 |

启动时读取 `embedding_model` 字段，与当前使用模型对比，不一致则提示重新索引。

---

## 6. 支持的文件格式

| 格式 | 解析库 |
|---|---|
| PDF（`.pdf`） | pdfplumber |
| Word（`.docx`） | python-docx |
| Word（`.doc`） | textract / antiword |
| Excel（`.xlsx`/`.xls`） | openpyxl / pandas |
| CSV（`.csv`） | pandas |
| Markdown（`.md`） | 直接读取 |
| HTML（`.html`/`.htm`） | BeautifulSoup |
| 纯文本（`.txt`） | 直接读取 |
| 图片（`.jpg`/`.png`/`.webp` 等） | 视觉模型优先，降级 pytesseract |

---

## 7. LLM 集成

### 三种模式（统一 openai SDK 接口）

```
config.ini [llm] mode
    ├── ollama     → base_url=http://localhost:11434/v1, api_key="ollama"
    ├── lmstudio   → base_url=http://localhost:1234/v1, api_key="lm-studio"
    └── api        → base_url=config, api_key=config
```

### 图片解析降级策略

1. 启动时检测当前 LLM 模型是否支持视觉（发送测试图片）
2. 不支持视觉 → 直接使用 pytesseract OCR
3. 支持视觉但超时（`config.ini vision_timeout`）→ 降级 pytesseract OCR

---

## 8. 数据录入策略

| 来源 | 存储方式 |
|---|---|
| 本地文件 | 记录原始文件路径，不复制文件 |
| 本地文件夹 | 记录文件夹路径，遍历索引，不复制 |
| 网页（浏览器插件） | 抓取内容保存至 `data/uploads/` |
| 手动粘贴文字 | 保存为 `.txt` 至 `data/uploads/` |

### 文件变更处理

- 启动时校验数据库中 `embedding_model` 与当前配置是否一致，不一致提示重新索引
- 文件删除 → 自动删除对应 chunks 和 document 记录
- 文件修改（哈希变化）→ 删除旧 chunks，重新解析索引
- 新增文件 → 自动解析索引

---

## 9. 前端界面

### 布局

```
+--180px---+--------flex--------+
|          |  顶部栏（标题+操作）  |
|  侧边栏  +--------------------+
|          |                    |
|  分类树  |    主内容区          |
|  文档列表 |  (搜索/文档/对话)   |
|          |                    |
|  ⚙️ 设置  |                    |
+----------+--------------------+
```

### 侧边栏
- 顶部实时搜索框（语义搜索）
- 虚拟分类树（增删文件夹，拖拽排序）
- 底部：设置入口 + 索引状态指示器（"索引中…" / "已同步"）

### 主内容区（三视图切换）
1. **搜索结果页** — 卡片列表，显示匹配片段高亮、来源文档、相似度分数
2. **文档详情页** — 原文内容 + 右侧元数据（标签、分类、原始路径）
3. **AI 对话页** — 左侧流式对话，右侧显示引用来源片段（可点击跳转文档）

### 录入入口
顶部栏"+"按钮 → 下拉菜单：
- 上传文件
- 添加本地文件路径
- 添加本地文件夹路径
- 粘贴文字
- （由浏览器插件触发）保存当前网页

### 设置页
- LLM 模式切换（Ollama / LM Studio / 云端 API）
- API Key / Base URL 配置
- 切片参数（chunk size / overlap）
- Top-K 检索数量
- 文件监听模式（自动/手动）+ 间隔时间
- 重新索引按钮
- LangChain 开关

---

## 10. 浏览器插件（Chrome/Edge Manifest V3）

- 点击插件图标 → 弹出页面显示当前网页标题和摘要
- 选择目标虚拟分类
- 点击"保存到知识库" → 调用 `POST /api/knowledge/web`
- 抓取网页正文（去广告/导航栏），保存至 `data/uploads/`

---

## 11. RAG 数据流

```
用户提问
    ↓
bge-m3 将问题向量化
    ↓
sqlite-vec 检索 Top-K 相关片段
    ↓
拼装 Prompt（系统提示 + 相关片段 + 用户问题）
    ↓
LLM 流式生成回答
    ↓
前端实时显示 + 附带引用来源
```

---

## 12. 启动流程

1. 读取 `config.ini`
2. 校验 SQLite 数据库中嵌入模型记录是否与当前一致
3. 检测 LLM 是否在线、是否支持视觉
4. 启动文件夹监听服务（如 `watcher.mode = auto`）
5. 启动 FastAPI 服务（默认 `http://localhost:8000`）
6. 自动打开浏览器访问前端

---

## 13. 打包与分发

### 方案：PyInstaller（后端）+ Vue 静态构建（前端）

分发产物为一个 zip 压缩包，解压即用：

```
knowledgeAI-dist/
├── knowledgeAI(.exe)    # PyInstaller 打包的后端可执行文件
├── frontend/            # Vue build 产物（静态文件）
│   └── dist/
├── data/                # 数据目录（首次运行自动创建）
└── config.ini           # 用户配置文件
```

### 平台支持

| 平台 | 可执行文件 | 打包命令 |
|---|---|---|
| Windows | `knowledgeAI.exe` | `pyinstaller --onefile main.py` |
| Linux | `knowledgeAI` | `pyinstaller --onefile main.py` |
| macOS | `knowledgeAI` | `pyinstaller --onefile main.py` |

### 启动流程

1. 用户双击可执行文件
2. 后端启动，自动 serve 前端静态文件（`frontend/dist/`）
3. 自动打开默认浏览器访问 `http://localhost:8000`

### 注意事项

- bge-m3 模型文件较大（~570MB），首次运行自动下载到 `data/models/`，后续离线可用
- pytesseract 依赖系统级 Tesseract，打包时需提示用户安装或内嵌二进制

---

## 14. 未来可扩展方向（当前不实现）

- 多用户支持
- 移动端适配
- 知识图谱可视化
