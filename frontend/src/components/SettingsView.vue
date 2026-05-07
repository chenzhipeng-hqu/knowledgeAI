<!-- frontend/src/components/SettingsView.vue -->
<template>
  <div class="settings-view">
    <h2>设置</h2>
    <p class="desc">设置保存在项目根目录的 <code>config.ini</code> 文件中，修改后需重启后端生效。</p>

    <section>
      <h3>LLM 配置</h3>
      <div class="field">
        <label>模式</label>
        <select v-model="cfg.llm_mode">
          <option value="ollama">Ollama（本地）</option>
          <option value="lmstudio">LM Studio（本地）</option>
          <option value="api">云端 API</option>
        </select>
      </div>
      <template v-if="cfg.llm_mode === 'ollama'">
        <div class="field">
          <label>Ollama 地址</label>
          <input v-model="cfg.ollama_base_url" />
        </div>
        <div class="field">
          <label>模型名称</label>
          <input v-model="cfg.ollama_model" />
        </div>
      </template>
      <template v-if="cfg.llm_mode === 'lmstudio'">
        <div class="field">
          <label>LM Studio 地址</label>
          <input v-model="cfg.lmstudio_base_url" />
        </div>
        <div class="field">
          <label>模型名称</label>
          <input v-model="cfg.lmstudio_model" />
        </div>
      </template>
      <template v-if="cfg.llm_mode === 'api'">
        <div class="field">
          <label>API 地址</label>
          <input v-model="cfg.api_base_url" />
        </div>
        <div class="field">
          <label>API 类型</label>
          <select v-model="cfg.api_type">
            <option value="auto">自动检测</option>
            <option value="openai">OpenAI 兼容</option>
            <option value="anthropic">Anthropic</option>
          </select>
        </div>
        <div class="field">
          <label>API Key</label>
          <input type="password" v-model="cfg.api_key" />
        </div>
        <div class="field">
          <label>模型名称</label>
          <input v-model="cfg.api_model" />
        </div>
      </template>
      <div class="test-area">
        <button class="test-btn" @click="testLLM" :disabled="testing">
          {{ testing ? '测试中…' : '🔌 测试连接' }}
        </button>
        <span v-if="testResult" :class="testResult.ok ? 'test-ok' : 'test-err'">
          {{ testResult.ok
            ? `✅ 模型回复：${testResult.reply}${testResult.detected_type ? ` (检测为 ${testResult.detected_type})` : ''}`
            : `❌ 连接失败：${testResult.error}` }}
        </span>
      </div>
    </section>

    <section>
      <h3>检索参数</h3>
      <div class="field">
        <label>切片大小 (chunk_size)</label>
        <input type="number" v-model.number="cfg.chunk_size" />
      </div>
      <div class="field">
        <label>切片重叠 (chunk_overlap)</label>
        <input type="number" v-model.number="cfg.chunk_overlap" />
      </div>
      <div class="field">
        <label>Top-K 检索数量</label>
        <input type="number" v-model.number="cfg.top_k" />
      </div>
    </section>

    <section>
      <h3>文件监听</h3>
      <div class="field">
        <label>模式</label>
        <select v-model="cfg.watcher_mode">
          <option value="auto">自动（后台监听）</option>
          <option value="manual">手动触发</option>
        </select>
      </div>
      <div class="field" v-if="cfg.watcher_mode === 'auto'">
        <label>检测间隔（秒）</label>
        <input type="number" v-model.number="cfg.watcher_interval" />
      </div>
    </section>

    <section>
      <h3>高级</h3>
      <div class="field">
        <label>使用 LangChain</label>
        <input type="checkbox" v-model="cfg.use_langchain" />
      </div>
      <div class="field">
        <label>视觉模型超时（秒）</label>
        <input type="number" v-model.number="cfg.vision_timeout" />
      </div>
    </section>

    <div class="actions">
      <button class="save-btn" @click="saveConfig">保存配置（需重启后端）</button>
    </div>
    <p v-if="saved" class="saved-msg">✅ 配置已保存到 config.ini，请重启后端生效</p>
  </div>
</template>

<script setup>
import { ref, onMounted, watch } from 'vue'
import axios from 'axios'

const saved = ref(false)
const cfg = ref({
  llm_mode: 'ollama',
  ollama_base_url: 'http://localhost:11434',
  ollama_model: 'llama3',
  lmstudio_base_url: 'http://localhost:1234/v1',
  lmstudio_model: 'local-model',
  api_base_url: 'https://api.anthropic.com',
  api_key: '',
  api_model: 'claude-sonnet-4-6',
  api_type: 'auto',
  chunk_size: 512,
  chunk_overlap: 64,
  top_k: 5,
  watcher_mode: 'auto',
  watcher_interval: 60,
  use_langchain: false,
  vision_timeout: 10,
})

const testing = ref(false)
const testResult = ref(null)

watch(() => cfg.value.llm_mode, () => { testResult.value = null })

onMounted(async () => {
  try {
    const res = await axios.get('/api/settings')
    Object.assign(cfg.value, res.data)
  } catch (_) {}
})

async function saveConfig() {
  try {
    await axios.post('/api/settings', cfg.value)
    saved.value = true
    setTimeout(() => { saved.value = false }, 4000)
  } catch (_) {
    alert('保存失败，请检查后端是否运行')
  }
}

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
</script>

<style scoped>
.settings-view { max-width: 780px; }
.settings-view h2 { margin-bottom: 8px; }
.desc { font-size: 13px; color: #888; margin-bottom: 24px; }
.desc code { background: #f0f0f0; padding: 1px 4px; border-radius: 3px; }
section { background: #fff; border-radius: 8px; padding: 16px 20px; margin-bottom: 16px; }
section h3 { font-size: 14px; margin-bottom: 14px; color: #444; }
.field { display: flex; align-items: center; gap: 12px; margin-bottom: 10px; }
.field label { width: 160px; font-size: 13px; color: #555; flex-shrink: 0; }
.field input[type="text"], .field input[type="password"], .field input[type="number"], .field select {
  flex: 1; padding: 6px 10px; border: 1px solid #ddd; border-radius: 6px; font-size: 13px;
}
.actions { margin-top: 8px; }
.save-btn {
  padding: 9px 24px; background: #3b82f6; color: #fff;
  border: none; border-radius: 6px; cursor: pointer; font-size: 14px;
}
.save-btn:hover { background: #2563eb; }
.saved-msg { margin-top: 10px; font-size: 13px; color: #16a34a; }
.test-area { display: flex; align-items: center; gap: 10px; margin-top: 4px; }
.test-btn {
  padding: 6px 14px; background: #f5f5f5; border: 1px solid #ddd;
  border-radius: 6px; cursor: pointer; font-size: 13px;
}
.test-btn:disabled { opacity: 0.6; cursor: not-allowed; }
.test-btn:hover:not(:disabled) { background: #e8e8e8; }
.test-ok { font-size: 13px; color: #16a34a; }
.test-err { font-size: 13px; color: #dc2626; }
</style>
