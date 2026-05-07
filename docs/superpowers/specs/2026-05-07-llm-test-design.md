# LLM 连接测试功能 设计文档

**日期：** 2026-05-07
**项目：** knowledgeAI
**状态：** 待实现

---

## 1. 概述

在设置页的 LLM 配置区块增加「🔌 测试连接」按钮。点击后使用**前端当前填写的配置**（无需先保存）向后端发起测试请求，后端临时构建 OpenAI client 并发送一条简单消息，验证模型是否可用，结果实时显示在按钮旁。

---

## 2. 不在范围内

- 测试嵌入模型（embedder）
- 测试视觉能力
- 保存配置后自动测试

---

## 3. 后端：llm 路由

### 新增文件

`backend/routers/llm.py`

### 接口

**`POST /api/llm/test`**

请求体（所有字段均为必填，与 SettingsPayload 中的 LLM 相关字段一致）：

```json
{
  "llm_mode": "ollama",
  "ollama_base_url": "http://localhost:11434",
  "ollama_model": "llama3",
  "lmstudio_base_url": "http://localhost:1234/v1",
  "lmstudio_model": "local-model",
  "api_base_url": "https://api.anthropic.com",
  "api_key": "",
  "api_model": "claude-sonnet-4-6"
}
```

后端逻辑：
1. 根据 `llm_mode` 临时构建 OpenAI client（与 LLMService._build_client 逻辑相同）
2. 发送消息 `{"role": "user", "content": "reply ok"}`，`max_tokens=5`，`timeout=10`
3. 成功 → 返回 `{"ok": true, "reply": "<模型回复文字>"}`
4. 失败（任何异常）→ 返回 `{"ok": false, "error": "<str(e) 的前200字符>"}`
5. **始终返回 HTTP 200**，不 raise HTTPException，由 `ok` 字段表示结果

### 注册

`backend/main.py` 的 `create_app()` 中加入：

```python
from backend.routers.llm import make_llm_router
app.include_router(make_llm_router())
```

---

## 4. 前端改动

### api.js

新增方法（放在 browseFolder 之后）：

```javascript
testLLM: (cfg) => http.post('/llm/test', cfg),
```

### SettingsView.vue

**模板改动：** 在 LLM 配置 section 的最后一个 `</template>`（即 api mode 条件块）之后、`</section>` 之前，加入：

```html
<div class="test-area">
  <button class="test-btn" @click="testLLM" :disabled="testing">
    {{ testing ? '测试中…' : '🔌 测试连接' }}
  </button>
  <span v-if="testResult" :class="testResult.ok ? 'test-ok' : 'test-err'">
    {{ testResult.ok ? `✅ 模型回复：${testResult.reply}` : `❌ 连接失败：${testResult.error}` }}
  </span>
</div>
```

**script 改动：**

新增响应式状态：
```javascript
const testing = ref(false)
const testResult = ref(null)
```

切换 llm_mode 时清除结果（在已有 cfg ref 定义后加 watch）：
```javascript
watch(() => cfg.value.llm_mode, () => { testResult.value = null })
```

新增 testLLM 函数：
```javascript
async function testLLM() {
  testing.value = true
  testResult.value = null
  try {
    const res = await axios.post('/api/llm/test', cfg.value)
    testResult.value = res.data
  } catch (e) {
    testResult.value = { ok: false, error: '请求失败，请检查后端是否运行' }
  } finally {
    testing.value = false
    setTimeout(() => { testResult.value = null }, 5000)
  }
}
```

**style 改动：** 新增样式：
```css
.test-area { display: flex; align-items: center; gap: 10px; margin-top: 4px; }
.test-btn {
  padding: 6px 14px; background: #f5f5f5; border: 1px solid #ddd;
  border-radius: 6px; cursor: pointer; font-size: 13px;
}
.test-btn:disabled { opacity: 0.6; cursor: not-allowed; }
.test-btn:hover:not(:disabled) { background: #e8e8e8; }
.test-ok { font-size: 13px; color: #16a34a; }
.test-err { font-size: 13px; color: #dc2626; }
```

---

## 5. 数据流

```
用户填写 LLM 配置（未保存）
    ↓
点击「🔌 测试连接」
    ↓
前端 POST /api/llm/test（传入 cfg 全部字段）
    ↓
后端根据 llm_mode 临时构建 OpenAI client
    ↓
发送 "reply ok"，max_tokens=5，timeout=10s
    ↓
成功 → {"ok": true, "reply": "..."}
失败 → {"ok": false, "error": "..."}
    ↓
前端显示结果，5秒后自动清除
```

---

## 6. 错误处理

| 情况 | 后端行为 | 前端展示 |
|------|----------|----------|
| 模型正常回复 | `{"ok": true, "reply": "..."}` | `✅ 模型回复：...` |
| 连接超时 | `{"ok": false, "error": "..."}` | `❌ 连接失败：...` |
| API Key 无效 | `{"ok": false, "error": "..."}` | `❌ 连接失败：...` |
| 模型不存在 | `{"ok": false, "error": "..."}` | `❌ 连接失败：...` |
| 后端未运行 | axios 请求异常 | `❌ 连接失败：请求失败，请检查后端是否运行` |
