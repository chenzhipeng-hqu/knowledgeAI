<!-- frontend/src/components/IngestModal.vue -->
<template>
  <div class="modal-overlay" @click.self="$emit('close')">
    <div class="modal">
      <h3>添加到知识库</h3>

      <div class="tabs">
        <button v-for="t in tabs" :key="t.id"
          :class="{ active: tab === t.id }" @click="tab = t.id">
          {{ t.label }}
        </button>
      </div>

      <!-- 进度条 -->
      <div v-if="loading" class="progress-wrap">
        <div class="progress-bar" :style="{ width: progress + '%' }"></div>
        <span class="progress-label">{{ progressLabel }}</span>
      </div>

      <!-- 粘贴文字 -->
      <div v-if="tab === 'paste'" class="tab-content">
        <input v-model="form.title" placeholder="标题" />
        <textarea v-model="form.content" placeholder="粘贴文字内容…" rows="6" />
        <p v-if="errorMsg" class="error-msg">❌ {{ errorMsg }}</p>
        <button class="submit" @click="submitPaste" :disabled="loading">
          {{ loading ? '保存中…' : '保存' }}
        </button>
      </div>

      <!-- 本地文件路径 -->
      <div v-if="tab === 'file'" class="tab-content">
        <div class="path-row">
          <input v-model="form.path" placeholder="文件绝对路径，如 /home/user/doc.pdf" />
          <button class="browse-btn" @click="browseFile" :disabled="browsing">
            {{ browsing ? '选择中…' : '📂 浏览…' }}
          </button>
        </div>
        <p v-if="browseError" class="browse-error">{{ browseError }}</p>
        <input v-model="form.title" placeholder="标题（可选）" />
        <p v-if="errorMsg" class="error-msg">❌ {{ errorMsg }}</p>
        <button class="submit" @click="submitFile" :disabled="loading">
          {{ loading ? '索引中…' : '添加' }}
        </button>
      </div>

      <!-- 本地文件夹路径 -->
      <div v-if="tab === 'folder'" class="tab-content">
        <div class="path-row">
          <input v-model="form.path" placeholder="文件夹绝对路径，如 /home/user/notes/" />
          <button class="browse-btn" @click="browseFolder" :disabled="browsing">
            {{ browsing ? '选择中…' : '📂 浏览…' }}
          </button>
        </div>
        <p v-if="browseError" class="browse-error">{{ browseError }}</p>
        <p v-if="errorMsg" class="error-msg">❌ {{ errorMsg }}</p>
        <button class="submit" @click="submitFolder" :disabled="loading">
          {{ loading ? '扫描中…' : '添加文件夹' }}
        </button>
        <p v-if="result" class="result">{{ result }}</p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { api } from '../api'
import { useStore } from '../store'

const emit = defineEmits(['close'])
const store = useStore()
const tab = ref('paste')
const tabs = [
  { id: 'paste', label: '粘贴文字' },
  { id: 'file', label: '本地文件' },
  { id: 'folder', label: '文件夹' },
]
const form = ref({ title: '', content: '', path: '' })
const loading = ref(false)
const result = ref('')
const errorMsg = ref('')
const browsing = ref(false)
const browseError = ref('')
const progress = ref(0)
const progressLabel = ref('')

let progressTimer = null

function startProgress(label) {
  progress.value = 0
  progressLabel.value = label
  clearInterval(progressTimer)
  // 匀速推进到 90%，每 200ms 增加约 1.5%
  progressTimer = setInterval(() => {
    if (progress.value < 90) {
      progress.value = Math.min(90, progress.value + 1.5)
    }
  }, 200)
}

function finishProgress() {
  clearInterval(progressTimer)
  progress.value = 100
  progressLabel.value = '完成'
  setTimeout(() => { progress.value = 0 }, 600)
}

function resetProgress() {
  clearInterval(progressTimer)
  progress.value = 0
}

async function submitPaste() {
  if (!form.value.title || !form.value.content) return
  loading.value = true
  errorMsg.value = ''
  startProgress('保存中…')
  try {
    await api.ingestPaste(form.value.title, form.value.content)
    finishProgress()
    store.indexStatus = 'indexing'
    await store.loadDocuments()
    setTimeout(() => { store.indexStatus = 'synced' }, 3000)
    emit('close')
  } catch (e) {
    resetProgress()
    if (!e.response) {
      errorMsg.value = '无法连接后端，请确认后端已启动'
    } else {
      errorMsg.value = e.response?.data?.detail || '保存失败，请检查后端日志'
    }
  } finally {
    loading.value = false
  }
}

async function submitFile() {
  if (!form.value.path) return
  loading.value = true
  errorMsg.value = ''
  startProgress('索引中…')
  try {
    await api.ingestFilePath(form.value.path, form.value.title || null)
    finishProgress()
    store.indexStatus = 'indexing'
    await store.loadDocuments()
    setTimeout(() => { store.indexStatus = 'synced' }, 3000)
    emit('close')
  } catch (e) {
    resetProgress()
    if (!e.response) {
      errorMsg.value = '无法连接后端，请确认后端已启动'
    } else {
      errorMsg.value = e.response?.data?.detail || '添加失败，请检查路径是否正确或格式是否支持'
    }
  } finally {
    loading.value = false
  }
}

async function submitFolder() {
  if (!form.value.path) return
  loading.value = true
  result.value = ''
  errorMsg.value = ''
  startProgress('扫描中…')
  try {
    const res = await api.ingestFolderPath(form.value.path)
    finishProgress()
    result.value = `已添加 ${res.data.count} 个文档`
    store.indexStatus = 'indexing'
    await store.loadDocuments()
    setTimeout(() => { store.indexStatus = 'synced' }, 5000)
  } catch (e) {
    resetProgress()
    if (!e.response) {
      errorMsg.value = '无法连接后端，请确认后端已启动'
    } else {
      errorMsg.value = e.response?.data?.detail || '添加失败，请检查路径是否正确'
    }
  } finally {
    loading.value = false
  }
}

async function browseFile() {
  browsing.value = true
  browseError.value = ''
  try {
    const res = await api.browseFile()
    if (res.data.path) {
      form.value.path = res.data.path
    }
  } catch (e) {
    const msg = e.response?.data?.detail
    if (msg) browseError.value = msg
  } finally {
    browsing.value = false
  }
}

async function browseFolder() {
  browsing.value = true
  browseError.value = ''
  try {
    const res = await api.browseFolder()
    if (res.data.path) {
      form.value.path = res.data.path
    }
  } catch (e) {
    const msg = e.response?.data?.detail
    if (msg) browseError.value = msg
  } finally {
    browsing.value = false
  }
}
</script>

<style scoped>
.modal-overlay {
  position: fixed; inset: 0; background: rgba(0,0,0,0.4);
  display: flex; align-items: center; justify-content: center; z-index: 100;
}
.modal {
  background: #fff; border-radius: 12px; padding: 24px;
  width: 480px; max-width: 90vw;
}
.modal h3 { margin-bottom: 16px; font-size: 16px; }
.tabs { display: flex; gap: 8px; margin-bottom: 16px; }
.tabs button {
  padding: 6px 14px; border: 1px solid #ddd; border-radius: 20px;
  cursor: pointer; background: #f5f5f5; font-size: 13px;
}
.tabs button.active { background: #3b82f6; color: #fff; border-color: #3b82f6; }
.progress-wrap {
  position: relative; height: 20px; background: #f0f0f0;
  border-radius: 10px; margin-bottom: 14px; overflow: hidden;
}
.progress-bar {
  height: 100%; background: #3b82f6;
  border-radius: 10px; transition: width 0.2s ease;
}
.progress-label {
  position: absolute; inset: 0; display: flex; align-items: center;
  justify-content: center; font-size: 11px; color: #fff; font-weight: 500;
}
.tab-content { display: flex; flex-direction: column; gap: 10px; }
.tab-content input, .tab-content textarea {
  padding: 8px 12px; border: 1px solid #ddd; border-radius: 6px;
  font-size: 14px; font-family: inherit;
}
.submit {
  padding: 8px 16px; background: #3b82f6; color: #fff;
  border: none; border-radius: 6px; cursor: pointer; font-size: 14px;
}
.submit:disabled { opacity: 0.6; cursor: not-allowed; }
.result { font-size: 13px; color: #16a34a; }
.path-row { display: flex; gap: 6px; }
.path-row input { flex: 1; }
.browse-btn {
  padding: 7px 12px; background: #f5f5f5; border: 1px solid #ddd;
  border-radius: 6px; cursor: pointer; font-size: 13px; white-space: nowrap;
}
.browse-btn:disabled { opacity: 0.6; cursor: not-allowed; }
.browse-btn:hover:not(:disabled) { background: #e8e8e8; }
.browse-error { font-size: 12px; color: #dc2626; }
.error-msg { font-size: 12px; color: #dc2626; margin: 0; }
</style>
