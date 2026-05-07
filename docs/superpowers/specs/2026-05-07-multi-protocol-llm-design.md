# 多协议 LLM 支持设计文档

**日期：** 2026-05-07
**项目：** knowledgeAI
**状态：** 待实现

---

## 1. 背景

现有 `api` 模式统一使用 openai SDK（`/v1/chat/completions`）。实际使用的 seewo 代理服务采用 Anthropic 原生协议（`/v1/messages`），两者不兼容，导致连接测试、对话、标签生成均失败。

---

## 2. 范围

**本次实现：**
- `api` 模式新增 `api_type` 字段（`auto` / `openai` / `anthropic`）
- `LLMService` 内部支持 anthropic SDK，对外接口不变
- 设置页新增 API 类型下拉
- 测试连接接口支持 anthropic 协议

**不在范围：**
- Ollama / LM Studio 模式改动
- Google Gemini、Azure OpenAI 等其他协议
- 嵌入模型（Embedder）协议变更

---

## 3. 配置层

### config.ini

```ini
[llm]
api_type = auto   # openai | anthropic | auto
```

新增字段，默认 `auto`，放在现有 `[llm]` 段内。

### backend/config.py

`Settings` 类新增属性：

```python
@property
def api_type(self) -> str:
    return self._cfg.get("llm", "api_type", fallback="auto")
```

### auto 检测规则

在运行时判断，不写入配置：

| 条件 | 判断结果 |
|------|----------|
| `api_type == "openai"` | openai |
| `api_type == "anthropic"` | anthropic |
| `api_type == "auto"` 且 `api_base_url` 含 `anthropic.com` | anthropic |
| 其他 | openai |

---

## 4. LLMService 层

### 依赖

```
pip install anthropic
```

添加到 `requirements.txt`。

### 新增方法 `_resolve_api_type() -> str`

```python
def _resolve_api_type(self) -> str:
    t = self.settings.api_type
    if t != "auto":
        return t
    if "anthropic.com" in self.settings.api_base_url:
        return "anthropic"
    return "openai"
```

仅在 `llm_mode == "api"` 时调用。Ollama / LM Studio 模式不受影响。

### `_build_client()` 改造

`api` 分支根据 `_resolve_api_type()` 返回不同客户端：
- `openai`：现有逻辑，返回 `OpenAI(...)`
- `anthropic`：返回 `anthropic.Anthropic(base_url=..., api_key=...)`

`self.client` 类型变为 `OpenAI | anthropic.Anthropic`。

### `chat_stream()` 改造

```python
def chat_stream(self, messages: list[dict]):
    if isinstance(self.client, anthropic.Anthropic):
        # 转换消息格式：提取 system prompt，其余传 messages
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
        # 现有 openai 逻辑
        stream = self.client.chat.completions.create(
            model=self._get_model(),
            messages=messages,
            stream=True,
        )
        for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta
```

`chat_stream` 改为 **generator 函数**（使用 `yield`），而不再返回 SDK 流对象。路由层 `chat.py` 的 `generate()` 需相应调整（直接迭代 `llm.chat_stream(messages)`）。

辅助函数 `_split_system(messages)` 提取第一条 `role=system` 消息为 system prompt，其余作为 messages 列表。

### `generate_tags()` 改造

```python
def generate_tags(self, content: str) -> list[str]:
    try:
        if isinstance(self.client, anthropic.Anthropic):
            response = self.client.messages.create(
                model=self._get_model(),
                messages=[{"role": "user", "content": ...}],
                max_tokens=100,
            )
            tags_str = response.content[0].text.strip()
        else:
            # 现有逻辑不变
            ...
        return [t.strip() for t in tags_str.split(",") if t.strip()]
    except Exception:
        return []
```

### `check_vision_support()` 改造

Anthropic 分支：发送含图片的 `messages.create()` 请求（使用 `image` 类型 content block）。失败则 `_vision_supported = False`，与现有行为一致。

---

## 5. 设置页

### backend/routers/settings.py

`SettingsPayload` 新增：
```python
api_type: str = "auto"
```

GET 返回增加 `"api_type": cfg.get("llm", "api_type", fallback="auto")`。

POST 写入 `cfg.set("llm", "api_type", body.api_type)`。

### frontend/src/components/SettingsView.vue

`api` 模式条件块内，`API 地址` 字段之后、`API Key` 之前，新增：

```html
<div class="field">
  <label>API 类型</label>
  <select v-model="cfg.api_type">
    <option value="auto">自动检测</option>
    <option value="openai">OpenAI 兼容</option>
    <option value="anthropic">Anthropic</option>
  </select>
</div>
```

`cfg` 默认值新增 `api_type: 'auto'`。

---

## 6. 测试连接

### backend/routers/llm.py

`LLMTestRequest` 新增：
```python
api_type: str = "auto"
```

`_resolve_api_type(req)` 模块级辅助函数（与 `LLMService._resolve_api_type` 相同逻辑）：

```python
def _resolve_api_type(req: LLMTestRequest) -> str:
    if req.api_type != "auto":
        return req.api_type
    if "anthropic.com" in req.api_base_url:
        return "anthropic"
    return "openai"
```

`test_llm` 的 `api` 分支：

```python
resolved = _resolve_api_type(req)
if resolved == "anthropic":
    import anthropic as _anthropic
    client = _anthropic.Anthropic(base_url=req.api_base_url, api_key=req.api_key)
    response = client.messages.create(
        model=req.api_model,
        messages=[{"role": "user", "content": "reply ok"}],
        max_tokens=5,
    )
    reply = response.content[0].text.strip()
else:
    # 现有 openai 逻辑
    ...
```

测试连接返回结果新增 `"detected_type"` 字段：
```json
{"ok": true, "reply": "Hi there!", "detected_type": "anthropic"}
```

前端在结果显示中附带 `(检测为 anthropic)` 提示。

---

## 7. 数据流

```
用户在设置页选 llm_mode=api, api_type=auto
    ↓
填写 api_base_url=https://navimaxx-cc.test.seewo.com
    ↓
点击「🔌 测试连接」
    ↓
前端 POST /api/llm/test（含 api_type=auto）
    ↓
后端 _resolve_api_type：url 不含 anthropic.com → openai
    ↓  （用户手动改为 anthropic）
后端 _resolve_api_type：api_type=anthropic → anthropic SDK
    ↓
anthropic.Anthropic.messages.create(...)
    ↓
返回 {"ok": true, "reply": "...", "detected_type": "anthropic"}
```

---

## 8. 错误处理

所有异常统一 catch `Exception`，截断 200 字符，redact api_key，与现有逻辑一致。不为 anthropic SDK 单独分类错误。

---

## 9. 测试计划

| 测试文件 | 新增用例 |
|---------|---------|
| `tests/test_routers_llm.py` | `api_type=anthropic` 成功（mock `anthropic.Anthropic`）|
| `tests/test_routers_llm.py` | `api_type=anthropic` 失败（mock 抛异常）|
| `tests/test_routers_llm.py` | `api_type=auto` + url 含 `anthropic.com` → 走 anthropic 分支 |
| `tests/test_routers_llm.py` | `api_type=auto` + 普通 url → 走 openai 分支 |
| `tests/test_llm.py` | `LLMService.chat_stream` anthropic 分支（mock SDK）|
| `tests/test_llm.py` | `LLMService.generate_tags` anthropic 分支（mock SDK）|

现有测试全部保留，不改动。
