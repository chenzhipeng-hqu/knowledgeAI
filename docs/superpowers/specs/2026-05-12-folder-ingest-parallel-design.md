# 文件夹批量入库提速 — 设计规格

**日期：** 2026-05-12
**状态：** 已批准

---

## 背景

当前 `ingest_folder` 对每个文件串行执行完整流程：
`parse_file → split_text → embed_batch(该文件的 chunks) → write DB`

对 20-200 个混合文件（PDF、docx、图片、txt 等）存在两个叠加瓶颈：
1. **解析串行**：PDF/docx 解析为 IO + CPU 密集，文件间无并发
2. **embedding 每文件单独调用**：bge-m3 在小 batch 下效率低，每文件几个 chunk 单独跑一次，CPU 热身开销被反复浪费

---

## 方案：并行解析 + 跨文件合并 embedding

### 四阶段流水线

```
阶段 1  并行解析（ThreadPoolExecutor, workers=4）
        每线程: parse_file(path) → (path, content, hash) | error
        as_completed 迭代，逐文件发送进度事件
        ↓
阶段 2  串行 DB 操作
        对每个解析结果：hash 重复检查 → INSERT documents
        重复/解析空 → 跳过，记录原因
        ↓
阶段 3  跨文件合并 embedding（核心提速点）
        收集所有成功文件的全部 chunks → 一次 embed_batch(全部 chunks)
        发送 embedding 进度事件 {type: 'embedding', chunks: N}
        embedding 失败 → 回滚已插入的 document 记录
        ↓
阶段 4  串行写 chunks
        vectorstore.add_chunk() 逐条写入
```

**workers=4**：硬编码，不暴露配置项。对 IO 密集的 PDF/docx 解析并发效果显著，图片的 LLM vision 调用（网络 IO）也受益。

---

## SSE 进度事件

与前端现有事件格式保持兼容，新增 `embedding` 类型：

| 事件 | 字段 | 说明 |
|------|------|------|
| `scan` | `total`, `path` | 扫描到文件总数 |
| `start` | `file`, `index`, `total` | 线程开始解析某文件 |
| `done` | `file`, `index`, `total`, `doc_id` | 解析 + 入库成功 |
| `skip` | `file`, `index`, `total`, `reason` | 重复或解析为空，跳过 |
| `error` | `file`, `index`, `total`, `reason` | 解析或入库失败 |
| `embedding` | `chunks` | 新增：进入合并 embedding 阶段，通知前端显示"向量化中…" |
| `finish` | `count`, `skipped`, `total` | 全部完成 |

并行解析时 `start`/`done`/`skip`/`error` 事件的文件顺序不固定，前端已按文件名匹配，兼容乱序。

---

## 错误处理

- **解析失败**：捕获异常，发送 `error` 事件，继续处理其他文件
- **重复文件**：发送 `skip` 事件，`reason='已存在'`
- **解析结果为空**：发送 `skip` 事件，`reason='解析为空'`
- **embed_batch 失败**：对本批次所有已插入的 document 记录执行 DELETE 回滚，发送全局 `error` 事件（无 `file` 字段）
- **单个 chunk 写入失败**：记录日志，不影响其他 chunks（最小化影响）

---

## 文件改动列表

| 文件 | 改动类型 | 说明 |
|------|----------|------|
| `backend/services/ingest.py` | 新增方法 | `ingest_folder_parallel(path, recursive, workers=4)` — 返回 generator，yield SSE 事件字典 |
| `backend/routers/knowledge.py` | 修改 | `/folder-path/stream` 端点改调 `ingest_folder_parallel`，处理新增 `embedding` 事件 |
| `frontend/src/components/IngestModal.vue` | 修改 | 处理 `embedding` 事件，在 log-header 显示"正在向量化 N 个块…" |

**不改动：**
- `ingest_folder`（旧非流式接口，保留兼容）
- `ingest_file`（单文件路径，保留不变）
- `embed_batch`（接口不变，只改调用方）

---

## 不在本次范围内

- embedding 阶段的并发（bge-m3 在 CPU 上单线程是最优的）
- workers 数量的用户配置
- 跨文件的增量 embedding（已有文件仅补充新 chunks）
