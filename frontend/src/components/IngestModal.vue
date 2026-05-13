<!-- frontend/src/components/IngestModal.vue -->
<template>
  <div class="modal-overlay">
    <div class="modal">
      <div class="modal-header">
        <h3>添加到知识库</h3>
        <button class="close-btn" @click="$emit('close')" :disabled="phase === 'loading'">✕</button>
      </div>

      <!-- 确认面板 -->
      <div v-if="phase === 'confirming'" class="confirm-panel">
        <p class="confirm-title">✅ 已入库：{{ confirmedTitle }}</p>

        <div class="suggest-cols">
          <!-- 标签列 -->
          <div class="suggest-col">
            <div class="col-label">标签</div>
            <div v-if="suggestLoading" class="spinner">加载推荐中…</div>
            <div v-else>
              <label v-for="tag in allTags" :key="tag" class="check-item">
                <input type="checkbox" v-model="selectedTags" :value="tag" />
                {{ tag }}
              </label>
              <p v-if="suggestError && allTags.length === 0" class="suggest-err">推荐失败，请手动输入</p>
            </div>
            <input
              v-model="newTagInput"
              placeholder="手动输入标签，Enter 追加"
              @keydown.enter.prevent="addManualTag"
              class="manual-input"
            />
          </div>

          <!-- 分类列 -->
          <div class="suggest-col">
            <div class="col-label">分类</div>
            <div v-if="suggestLoading" class="spinner">加载推荐中…</div>
            <div v-else>
              <label v-for="folder in allFolders" :key="folder" class="check-item">
                <input type="checkbox" v-model="selectedFolders" :value="folder" />
                {{ folder }}
              </label>
              <p v-if="suggestError && allFolders.length === 0" class="suggest-err">推荐失败，请手动输入</p>
            </div>
            <input
              v-model="newFolderInput"
              placeholder="手动输入分类，Enter 追加"
              @keydown.enter.prevent="addManualFolder"
              class="manual-input"
            />
          </div>
        </div>

        <p v-if="metaError" class="error-msg">❌ {{ metaError }}</p>

        <div class="confirm-actions">
          <button class="skip-btn" @click="$emit('close')">跳过</button>
          <button class="submit" @click="saveMeta" :disabled="metaSaving">
            {{ metaSaving ? '保存中…' : '确认并保存' }}
          </button>
        </div>
      </div>

      <!-- 正常填写面板 -->
      <template v-else>
        <div class="tabs">
          <button v-for="t in tabs" :key="t.id"
            :class="{ active: tab === t.id }" @click="tab = t.id">
            {{ t.label }}
          </button>
        </div>

        <!-- 进度条 -->
        <div v-if="phase === 'loading'" class="progress-wrap">
          <div class="progress-bar" :style="{ width: progress + '%' }"></div>
          <span class="progress-label">{{ progressLabel }}</span>
        </div>

        <!-- 粘贴文字 -->
        <div v-if="tab === 'paste'" class="tab-content">
          <input v-model="form.title" placeholder="标题" />
          <textarea v-model="form.content" placeholder="粘贴文字内容…" rows="6" />
          <p v-if="errorMsg" class="error-msg">❌ {{ errorMsg }}</p>
          <button class="submit" @click="submitPaste" :disabled="phase === 'loading'">
            {{ phase === 'loading' ? '保存中…' + elapsed : '保存' }}
          </button>
        </div>

        <!-- 上传文件 -->
        <div v-if="tab === 'upload'" class="tab-content">
          <label class="upload-area" :class="{ 'drag-over': dragging }"
            @dragover.prevent="dragging = true"
            @dragleave.prevent="dragging = false"
            @drop.prevent="onDrop">
            <input type="file" class="file-input" @change="onFileChange"
              accept=".txt,.md,.pdf,.docx,.doc,.xlsx,.xls,.csv,.html,.htm,.jpg,.jpeg,.png,.webp,.bmp,.tiff" />
            <span v-if="!uploadFile">📎 点击选择文件，或拖拽到此处<br /><small>支持 PDF、Word、Excel、图片、TXT 等</small></span>
            <span v-else>📄 {{ uploadFile.name }}<br /><small>{{ (uploadFile.size / 1024).toFixed(1) }} KB — 点击更换</small></span>
          </label>
          <p v-if="errorMsg" class="error-msg">❌ {{ errorMsg }}</p>
          <button class="submit" @click="submitUpload" :disabled="phase === 'loading' || !uploadFile">
            {{ phase === 'loading' ? '上传中…' + elapsed : '上传并入库' }}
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
          <button class="submit" @click="submitFile" :disabled="phase === 'loading'">
            {{ phase === 'loading' ? '索引中…' + elapsed : '添加' }}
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
          <label class="checkbox-row">
            <input type="checkbox" v-model="recursive" />
            扫描子文件夹
          </label>
          <p v-if="errorMsg" class="error-msg">❌ {{ errorMsg }}</p>
          <button class="submit" @click="submitFolder" :disabled="phase === 'loading'">
            {{ phase === 'loading' ? '扫描中…' + elapsed : '添加文件夹' }}
          </button>

          <!-- 处理日志框 -->
          <div v-if="logEntries.length > 0 || folderScanTotal > 0" class="log-box" ref="logBoxRef">
            <div class="log-header">
              <span v-if="embeddingChunks > 0">
                ⚙️ 正在向量化 {{ embeddingChunks }} 个块…
              </span>
              <span v-else-if="folderScanTotal > 0">
                📁 共 {{ folderScanTotal }} 个文件 &nbsp;—&nbsp;
                ✅ {{ logDoneCount }} 入库 &nbsp;
                <span v-if="logSkipCount > 0">⚠️ {{ logSkipCount }} 跳过 &nbsp;</span>
                <span v-if="logErrorCount > 0">❌ {{ logErrorCount }} 失败</span>
              </span>
              <span v-else>扫描中…</span>
            </div>
            <div class="log-entries">
              <div v-for="(entry, i) in logEntries" :key="i" :class="['log-entry', 'log-' + entry.status]">
                <span class="log-icon">{{ logIcon(entry.status) }}</span>
                <span class="log-name" :title="entry.file">{{ entry.file }}</span>
                <span class="log-status-text">{{ logStatusText(entry) }}</span>
              </div>
            </div>
          </div>

          <p v-if="result" class="result">{{ result }}</p>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup>
import { ref, nextTick, computed, onUnmounted } from 'vue'
import { api } from '../api'
import { useStore } from '../store'

const emit = defineEmits(['close'])
const store = useStore()
const tab = ref('paste')
const tabs = [
  { id: 'paste', label: '粘贴文字' },
  { id: 'upload', label: '上传文件' },
  { id: 'file', label: '本地文件' },
  { id: 'folder', label: '文件夹' },
]
const uploadFile = ref(null)
const form = ref({ title: '', content: '', path: '' })
const phase = ref('idle')   // 'idle' | 'loading' | 'confirming'
const result = ref('')
const errorMsg = ref('')
const browsing = ref(false)
const browseError = ref('')
const dragging = ref(false)
const recursive = ref(false)
const embeddingChunks = ref(0)   // >0 means embedding phase is active

// 文件夹 log 框
const logEntries = ref([])       // [{file, status: 'processing'|'done'|'skip'|'error', reason, index, total}]
const folderScanTotal = ref(0)
const logBoxRef = ref(null)

const logDoneCount = computed(() => logEntries.value.filter(e => e.status === 'done').length)
const logSkipCount = computed(() => logEntries.value.filter(e => e.status === 'skip').length)
const logErrorCount = computed(() => logEntries.value.filter(e => e.status === 'error').length)

function logIcon(status) {
  if (status === 'processing') return '⏳'
  if (status === 'done') return '✅'
  if (status === 'skip') return '⚠️'
  if (status === 'error') return '❌'
  return '•'
}

function logStatusText(entry) {
  const timer = entry.startMs
    ? '  ' + fmtTimer((entry.endMs ?? nowMs.value) - entry.startMs)
    : ''
  if (entry.status === 'processing') return `[${entry.index}/${entry.total}] 处理中…${timer}`
  if (entry.status === 'done') return `[${entry.index}/${entry.total}] 已入库${timer}`
  if (entry.status === 'skip') return `[${entry.index}/${entry.total}] 跳过（${entry.reason || '已存在'}）${timer}`
  if (entry.status === 'error') return `[${entry.index}/${entry.total}] 失败（${entry.reason || ''}）${timer}`
  return ''
}

async function scrollLogToBottom() {
  await nextTick()
  if (logBoxRef.value) {
    const el = logBoxRef.value.querySelector('.log-entries')
    if (el) el.scrollTop = el.scrollHeight
  }
}

function onFileChange(e) {
  uploadFile.value = e.target.files[0] || null
  errorMsg.value = ''
}

function onDrop(e) {
  dragging.value = false
  const f = e.dataTransfer.files[0]
  if (f) { uploadFile.value = f; errorMsg.value = '' }
}

async function submitUpload() {
  if (!uploadFile.value) return
  phase.value = 'loading'
  errorMsg.value = ''
  startTimer()
  startProgress('上传中…')
  try {
    const res = await api.ingestUpload(uploadFile.value)
    stopTimer()
    finishProgress()
    store.indexStatus = 'indexing'
    await store.loadDocuments()
    setTimeout(() => { store.indexStatus = 'synced' }, 3000)
    await enterConfirming(res.data.id, uploadFile.value.name)
  } catch (e) {
    stopTimer()
    resetProgress()
    phase.value = 'idle'
    if (!e.response) {
      errorMsg.value = '无法连接后端，请确认后端已启动'
    } else {
      errorMsg.value = e.response?.data?.detail || '上传失败，请检查文件格式'
    }
  }
}
const elapsed = ref('')
const progress = ref(0)
const progressLabel = ref('')

// 确认面板状态
const confirmedDocId = ref('')
const confirmedTitle = ref('')
const suggestLoading = ref(false)
const suggestError = ref(false)
const allTags = ref([])
const allFolders = ref([])
const selectedTags = ref([])
const selectedFolders = ref([])
const newTagInput = ref('')
const newFolderInput = ref('')
const metaError = ref('')
const metaSaving = ref(false)

let elapsedTimer = null
let elapsedSeconds = 0
let progressTimer = null
let nowMsTimer = null
const nowMs = ref(Date.now())

onUnmounted(() => {
  clearInterval(elapsedTimer)
  clearInterval(nowMsTimer)
  clearInterval(progressTimer)
})

function formatTime(s) {
  const h = String(Math.floor(s / 3600)).padStart(2, '0')
  const m = String(Math.floor((s % 3600) / 60)).padStart(2, '0')
  const sec = String(s % 60).padStart(2, '0')
  return `${h}:${m}:${sec}`
}

function fmtTimer(ms) {
  const s = Math.max(0, Math.floor(ms / 1000))
  const mm = String(Math.floor(s / 60)).padStart(2, '0')
  const ss = String(s % 60).padStart(2, '0')
  return `${mm}:${ss}`
}

function startTimer() {
  elapsedSeconds = 0
  elapsed.value = formatTime(0)
  clearInterval(elapsedTimer)
  elapsedTimer = setInterval(() => {
    elapsedSeconds++
    elapsed.value = formatTime(elapsedSeconds)
  }, 1000)
}

function stopTimer() {
  clearInterval(elapsedTimer)
  elapsed.value = ''
}

function startProgress(label) {
  progress.value = 0
  progressLabel.value = label
  clearInterval(progressTimer)
  progressTimer = setInterval(() => {
    if (progress.value < 90) progress.value = Math.min(90, progress.value + 1.5)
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

async function enterConfirming(docId, title) {
  confirmedDocId.value = docId
  confirmedTitle.value = title
  allTags.value = []
  allFolders.value = []
  selectedTags.value = []
  selectedFolders.value = []
  suggestError.value = false
  metaError.value = ''
  phase.value = 'confirming'
  suggestLoading.value = true
  try {
    const res = await api.suggestMeta(docId)
    allTags.value = res.data.tags
    allFolders.value = res.data.folders
    selectedTags.value = [...res.data.tags]
    selectedFolders.value = [...res.data.folders]
  } catch {
    suggestError.value = true
  } finally {
    suggestLoading.value = false
  }
}

function addManualTag() {
  const t = newTagInput.value.trim()
  if (t && !allTags.value.includes(t)) {
    allTags.value.push(t)
    selectedTags.value.push(t)
  }
  newTagInput.value = ''
}

function addManualFolder() {
  const f = newFolderInput.value.trim()
  if (f && !allFolders.value.includes(f)) {
    allFolders.value.push(f)
    selectedFolders.value.push(f)
  }
  newFolderInput.value = ''
}

async function saveMeta() {
  metaSaving.value = true
  metaError.value = ''
  try {
    await api.updateMeta(confirmedDocId.value, {
      add_tags: selectedTags.value,
      remove_tags: [],
      add_folders: selectedFolders.value,
      remove_folders: [],
    })
    await store.loadDocuments()
    emit('close')
  } catch (e) {
    metaError.value = e.response?.data?.detail || '保存失败，请重试'
  } finally {
    metaSaving.value = false
  }
}

async function submitPaste() {
  if (!form.value.title || !form.value.content) return
  phase.value = 'loading'
  errorMsg.value = ''
  startTimer()
  startProgress('保存中…')
  try {
    const res = await api.ingestPaste(form.value.title, form.value.content)
    stopTimer()
    finishProgress()
    store.indexStatus = 'indexing'
    await store.loadDocuments()
    setTimeout(() => { store.indexStatus = 'synced' }, 3000)
    await enterConfirming(res.data.id, form.value.title)
  } catch (e) {
    stopTimer()
    resetProgress()
    phase.value = 'idle'
    if (!e.response) {
      errorMsg.value = '无法连接后端，请确认后端已启动'
    } else {
      errorMsg.value = e.response?.data?.detail || '保存失败，请检查后端日志'
    }
  }
}

async function submitFile() {
  if (!form.value.path) return
  phase.value = 'loading'
  errorMsg.value = ''
  startTimer()
  startProgress('索引中…')
  try {
    const res = await api.ingestFilePath(form.value.path, form.value.title || null)
    stopTimer()
    finishProgress()
    store.indexStatus = 'indexing'
    await store.loadDocuments()
    setTimeout(() => { store.indexStatus = 'synced' }, 3000)
    const title = form.value.title || form.value.path.split('/').pop()
    await enterConfirming(res.data.id, title)
  } catch (e) {
    stopTimer()
    resetProgress()
    phase.value = 'idle'
    if (!e.response) {
      errorMsg.value = '无法连接后端，请确认后端已启动'
    } else {
      errorMsg.value = e.response?.data?.detail || '添加失败，请检查路径是否正确或格式是否支持'
    }
  }
}

async function submitFolder() {
  if (!form.value.path) return
  phase.value = 'loading'
  result.value = ''
  errorMsg.value = ''
  logEntries.value = []
  folderScanTotal.value = 0
  startTimer()
  nowMs.value = Date.now()
  nowMsTimer = setInterval(() => { nowMs.value = Date.now() }, 1000)

  try {
    const response = await fetch('/api/knowledge/folder-path/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ path: form.value.path, recursive: recursive.value })
    })
    if (!response.ok || !response.body) {
      const detail = (await response.json().catch(() => ({}))).detail
      throw new Error(detail || `HTTP ${response.status}`)
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() ?? ''

      for (const line of lines) {
        if (!line.startsWith('data: ')) continue
        let evt
        try { evt = JSON.parse(line.slice(6)) } catch { continue }

        if (evt.type === 'scan') {
          folderScanTotal.value = evt.total
        } else if (evt.type === 'embedding') {
          embeddingChunks.value = evt.chunks
        } else if (evt.type === 'start') {
          logEntries.value.push({ file: evt.file, status: 'processing', index: evt.index, total: evt.total, startMs: Date.now() })
          await scrollLogToBottom()
        } else if (evt.type === 'done') {
          const entry = logEntries.value.find(e => e.file === evt.file && e.status === 'processing')
          if (entry) { entry.status = 'done'; entry.index = evt.index; entry.total = evt.total; entry.endMs = Date.now() }
          await scrollLogToBottom()
        } else if (evt.type === 'skip') {
          const entry = logEntries.value.find(e => e.file === evt.file && e.status === 'processing')
          if (entry) { entry.status = 'skip'; entry.reason = evt.reason; entry.index = evt.index; entry.total = evt.total; entry.endMs = Date.now() }
          else logEntries.value.push({ file: evt.file, status: 'skip', reason: evt.reason, index: evt.index, total: evt.total })
          await scrollLogToBottom()
        } else if (evt.type === 'error' && evt.file) {
          const entry = logEntries.value.find(e => e.file === evt.file && e.status === 'processing')
          if (entry) { entry.status = 'error'; entry.reason = evt.reason; entry.index = evt.index; entry.total = evt.total; entry.endMs = Date.now() }
          else logEntries.value.push({ file: evt.file, status: 'error', reason: evt.reason, index: evt.index, total: evt.total })
          await scrollLogToBottom()
        } else if (evt.type === 'error' && !evt.file) {
          errorMsg.value = evt.reason || '添加失败'
        } else if (evt.type === 'finish') {
          embeddingChunks.value = 0
          result.value = `已入库 ${evt.count} 个，跳过 ${evt.skipped} 个`
          store.indexStatus = 'indexing'
          await store.loadDocuments()
          setTimeout(() => { store.indexStatus = 'synced' }, 5000)
        }
      }
    }
  } catch (e) {
    if (!e.message?.includes('fetch')) {
      errorMsg.value = e.message || '添加失败，请检查路径是否正确'
    } else {
      errorMsg.value = '无法连接后端，请确认后端已启动'
    }
  } finally {
    stopTimer()
    clearInterval(nowMsTimer)
    nowMsTimer = null
    embeddingChunks.value = 0
    phase.value = 'idle'
  }
}

async function browseFile() {
  browsing.value = true
  browseError.value = ''
  try {
    const res = await api.browseFile()
    if (res.data.path) form.value.path = res.data.path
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
    if (res.data.path) form.value.path = res.data.path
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
  width: 520px; max-width: 90vw;
}
.modal-header {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 16px;
}
.modal-header h3 { font-size: 16px; margin: 0; }
.close-btn {
  background: none; border: none; cursor: pointer;
  font-size: 16px; color: #888; padding: 2px 6px; border-radius: 4px;
  line-height: 1;
}
.close-btn:hover:not(:disabled) { background: #f0f0f0; color: #333; }
.close-btn:disabled { opacity: 0.3; cursor: not-allowed; }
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
.checkbox-row {
  display: flex; align-items: center; gap: 6px;
  font-size: 13px; color: #555; cursor: pointer;
}
.error-msg { font-size: 12px; color: #dc2626; margin: 0; }
.upload-area {
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  border: 2px dashed #cbd5e1; border-radius: 10px; padding: 28px 16px;
  cursor: pointer; text-align: center; font-size: 14px; color: #64748b;
  transition: border-color 0.2s, background 0.2s; min-height: 100px;
}
.upload-area:hover, .upload-area.drag-over {
  border-color: #3b82f6; background: #eff6ff; color: #1d4ed8;
}
.upload-area small { font-size: 11px; color: #94a3b8; margin-top: 4px; display: block; }
.file-input { display: none; }

/* 确认面板 */
.confirm-panel { display: flex; flex-direction: column; gap: 14px; }
.confirm-title { font-size: 14px; font-weight: 500; color: #16a34a; margin: 0; }
.suggest-cols { display: flex; gap: 16px; }
.suggest-col { flex: 1; display: flex; flex-direction: column; gap: 6px; }
.col-label { font-size: 12px; color: #888; font-weight: 500; }
.check-item {
  display: flex; align-items: center; gap: 6px;
  font-size: 13px; cursor: pointer; padding: 2px 0;
}
.spinner { font-size: 12px; color: #888; }
.suggest-err { font-size: 12px; color: #f59e0b; margin: 0; }
.manual-input {
  margin-top: 6px; padding: 5px 8px; border: 1px solid #ddd;
  border-radius: 6px; font-size: 13px; width: 100%; box-sizing: border-box;
}
.confirm-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 4px; }
.skip-btn {
  padding: 7px 16px; background: none; border: 1px solid #ddd;
  border-radius: 6px; cursor: pointer; font-size: 13px;
}
.skip-btn:hover { background: #f5f5f5; }

/* 处理日志框 */
.log-box {
  border: 1px solid #e2e8f0; border-radius: 8px;
  overflow: hidden; font-size: 12px;
}
.log-header {
  padding: 6px 10px; background: #f8fafc;
  border-bottom: 1px solid #e2e8f0; color: #555; font-weight: 500;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.log-entries {
  max-height: 200px; overflow-y: auto; padding: 4px 0;
}
.log-entry {
  display: flex; align-items: baseline; gap: 6px;
  padding: 3px 10px; line-height: 1.5;
}
.log-entry:hover { background: #f8fafc; }
.log-icon { flex-shrink: 0; font-size: 12px; }
.log-name {
  flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  color: #334155; font-family: monospace;
}
.log-status-text { flex-shrink: 0; color: #94a3b8; font-size: 11px; }
.log-done .log-name { color: #16a34a; }
.log-done .log-status-text { color: #86efac; }
.log-skip .log-name { color: #92400e; }
.log-skip .log-status-text { color: #fcd34d; }
.log-error .log-name { color: #dc2626; }
.log-error .log-status-text { color: #fca5a5; }
.log-processing .log-name { color: #2563eb; }
</style>
