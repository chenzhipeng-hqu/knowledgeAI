<!-- frontend/src/components/ModelDownloadModal.vue -->
<template>
  <div class="modal-overlay">
    <div class="modal">
      <h2>需要安装 AI 模型</h2>

      <!-- 初始状态 -->
      <template v-if="phase === 'idle'">
        <p>首次使用需要下载约 1.1GB 的嵌入模型（BAAI/bge-m3），下载完成后应用将自动重启。</p>
        <p class="hint">请确保网络连接正常，下载过程中请勿关闭程序。</p>
        <div class="btn-row">
          <button class="btn-primary" @click="startDownload">开始下载</button>
          <button class="btn-cancel" @click="dismiss">取消</button>
        </div>
      </template>

      <!-- 下载中 -->
      <template v-else-if="phase === 'downloading'">
        <p class="file-name">{{ currentFile || '准备中...' }}</p>
        <div class="progress-bar-track">
          <div class="progress-bar-fill" :style="{ width: percent + '%' }"></div>
        </div>
        <p class="progress-text">{{ percent }}%&nbsp;&nbsp;{{ downloadedMb }} / {{ totalMb }} MB</p>
        <button class="btn-cancel" @click="cancelDownload" :disabled="cancelling">
          {{ cancelling ? '取消中…' : '取消下载' }}
        </button>
      </template>

      <!-- 完成 -->
      <template v-else-if="phase === 'done'">
        <p class="success">✓ 下载完成，正在重启服务…</p>
        <p class="hint">{{ countdown }} 秒后自动刷新页面</p>
      </template>

      <!-- 出错 -->
      <template v-else-if="phase === 'error'">
        <p class="error">下载失败：{{ errorMsg }}</p>
        <button class="btn-primary" @click="startDownload">重试</button>
      </template>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'

const props = defineProps({
  initialDownloading: { type: Boolean, default: false }
})
const emit = defineEmits(['dismiss'])

const phase = ref('idle')       // idle | downloading | done | error
const currentFile = ref('')
const percent = ref(0)
const downloadedMb = ref(0)
const totalMb = ref(0)
const errorMsg = ref('')
const countdown = ref(3)
const cancelling = ref(false)

let eventSource = null
let countdownTimer = null

function connectSSE() {
  if (eventSource) eventSource.close()
  eventSource = new EventSource('/api/model/progress')

  eventSource.onmessage = (e) => {
    const data = JSON.parse(e.data)
    if (data.status === 'downloading') {
      currentFile.value = data.file || ''
      percent.value = Math.round(data.percent || 0)
      downloadedMb.value = data.downloaded_mb || 0
      totalMb.value = data.total_mb || 0
    } else if (data.status === 'done') {
      phase.value = 'done'
      eventSource.close()
      startCountdown()
    } else if (data.status === 'cancelled') {
      phase.value = 'idle'
      cancelling.value = false
      eventSource.close()
    } else if (data.status === 'error') {
      phase.value = 'error'
      errorMsg.value = data.message || '未知错误'
      eventSource.close()
    }
  }

  eventSource.onerror = () => {
    if (phase.value === 'downloading' && eventSource.readyState === EventSource.CLOSED) {
      phase.value = 'error'
      errorMsg.value = 'SSE 连接断开'
      eventSource.close()
    }
  }
}

async function startDownload() {
  phase.value = 'downloading'
  percent.value = 0
  currentFile.value = ''
  errorMsg.value = ''

  try {
    const res = await fetch('/api/model/download', { method: 'POST' })
    if (!res.ok) {
      phase.value = 'error'
      errorMsg.value = `启动下载失败 (${res.status})`
      return
    }
  } catch (e) {
    phase.value = 'error'
    errorMsg.value = '无法连接到服务器'
    return
  }
  connectSSE()
}

function startCountdown() {
  countdown.value = 3
  countdownTimer = setInterval(() => {
    countdown.value--
    if (countdown.value <= 0) {
      clearInterval(countdownTimer)
      window.location.reload()
    }
  }, 1000)
}

function dismiss() {
  emit('dismiss')
}

async function cancelDownload() {
  cancelling.value = true
  try {
    await fetch('/api/model/cancel', { method: 'POST' })
  } catch {
    cancelling.value = false
  }
}

onMounted(() => {
  if (props.initialDownloading) {
    phase.value = 'downloading'
    connectSSE()
  }
})

onUnmounted(() => {
  if (eventSource) eventSource.close()
  if (countdownTimer) clearInterval(countdownTimer)
})
</script>

<style scoped>
.modal-overlay {
  position: fixed; inset: 0;
  background: rgba(0,0,0,0.6);
  display: flex; align-items: center; justify-content: center;
  z-index: 9999;
}
.modal {
  background: #fff;
  border-radius: 12px;
  padding: 32px 40px;
  width: 480px;
  max-width: 90vw;
  box-shadow: 0 8px 32px rgba(0,0,0,0.2);
  display: flex; flex-direction: column; gap: 16px;
}
h2 { font-size: 1.2rem; font-weight: 600; }
p { color: #444; line-height: 1.6; }
.hint { color: #888; font-size: 0.85rem; }
.file-name { font-size: 0.85rem; color: #555; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.progress-bar-track {
  height: 8px; background: #e5e7eb; border-radius: 4px; overflow: hidden;
}
.progress-bar-fill {
  height: 100%; background: #3b82f6; border-radius: 4px;
  transition: width 0.3s ease;
}
.progress-text { font-size: 0.85rem; color: #666; }
.success { color: #16a34a; font-weight: 500; }
.error { color: #dc2626; }
.btn-primary {
  padding: 10px 24px; background: #3b82f6; color: #fff;
  border: none; border-radius: 8px; cursor: pointer; font-size: 1rem;
  align-self: flex-start;
}
.btn-primary:hover { background: #2563eb; }
.btn-cancel {
  padding: 10px 20px; background: #fff; color: #555;
  border: 1px solid #d1d5db; border-radius: 8px; cursor: pointer; font-size: 1rem;
  align-self: flex-start;
}
.btn-cancel:hover:not(:disabled) { background: #f3f4f6; }
.btn-cancel:disabled { opacity: 0.6; cursor: not-allowed; }
.btn-row { display: flex; gap: 10px; align-items: center; }
</style>
