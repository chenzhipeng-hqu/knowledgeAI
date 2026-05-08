<!-- frontend/src/components/ChatView.vue -->
<template>
  <div class="chat-view">
    <div class="chat-layout">
      <!-- 对话主区 -->
      <div class="chat-main">
        <div class="messages" ref="messagesEl">
          <div v-if="store.chatHistory.length === 0" class="empty-chat">
            <p>向你的知识库提问，AI 将基于知识库内容回答</p>
          </div>
          <div v-for="(msg, i) in store.chatHistory" :key="i"
            class="message" :class="msg.role">
            <div class="bubble" v-if="msg.role === 'user'">{{ msg.content }}</div>
            <div class="bubble md" v-else v-html="renderMd(msg.content)"></div>
          </div>
          <div v-if="streaming" class="message assistant">
            <div class="bubble md streaming" v-html="renderMd(streamingText) + '<span class=\'cursor\'>▌</span>'"></div>
          </div>
        </div>

        <div class="input-area">
          <textarea
            v-model="input"
            placeholder="输入问题，按 Enter 发送…"
            rows="2"
            @keydown.enter.exact.prevent="sendMessage"
          />
          <div class="input-actions">
            <button class="clear-btn" @click="store.clearChat()">清空对话</button>
            <button class="send-btn" @click="sendMessage" :disabled="streaming || !input.trim()">
              {{ streaming ? '回答中…' : '发送' }}
            </button>
          </div>
        </div>
      </div>

      <!-- 引用来源 -->
      <div class="sources-panel" v-if="store.chatSources.length">
        <h4>引用来源</h4>
        <div v-for="(s, i) in store.chatSources" :key="i" class="source-card">
          <div class="source-title">{{ s.doc_title }}</div>
          <p class="source-chunk">{{ s.chunk_content }}</p>
          <span class="source-score">{{ Math.round(s.score * 100) }}%</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, nextTick } from 'vue'
import { marked } from 'marked'
import { useStore } from '../store'
import { api } from '../api'

marked.setOptions({ breaks: true, gfm: true })

function renderMd(text) {
  return marked.parse(text || '')
}

const store = useStore()
const input = ref('')
const streaming = ref(false)
const streamingText = ref('')
const messagesEl = ref(null)

async function sendMessage() {
  const msg = input.value.trim()
  if (!msg || streaming.value) return
  input.value = ''

  store.chatHistory.push({ role: 'user', content: msg })
  streaming.value = true
  streamingText.value = ''

  // 获取引用来源
  try {
    const srcRes = await api.getChatSources(msg, store.chatHistory.slice(0, -1), store.selectedFolderId)
    store.chatSources = srcRes.data
  } catch (_) {}

  // 流式回答
  try {
    const res = await api.chatStream(
      msg,
      store.chatHistory.slice(0, -1).map(m => ({ role: m.role, content: m.content })),
      store.selectedFolderId
    )
    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      streamingText.value += decoder.decode(value)
      await nextTick()
      if (messagesEl.value) messagesEl.value.scrollTop = messagesEl.value.scrollHeight
    }
    store.chatHistory.push({ role: 'assistant', content: streamingText.value })
  } catch (e) {
    store.chatHistory.push({ role: 'assistant', content: `[错误：${e.message}]` })
  } finally {
    streaming.value = false
    streamingText.value = ''
    await nextTick()
    if (messagesEl.value) messagesEl.value.scrollTop = messagesEl.value.scrollHeight
  }
}
</script>

<style scoped>
.chat-view { height: 100%; }
.chat-layout { display: flex; gap: 16px; height: 100%; }
.chat-main { flex: 1; display: flex; flex-direction: column; background: #fff; border-radius: 8px; overflow: hidden; }
.messages { flex: 1; overflow-y: auto; padding: 16px; display: flex; flex-direction: column; gap: 12px; }
.empty-chat { color: #aaa; text-align: center; padding: 40px; }
.message { display: flex; }
.message.user { justify-content: flex-end; }
.message.assistant { justify-content: flex-start; }
.bubble {
  max-width: 75%; padding: 10px 14px; border-radius: 12px;
  font-size: 14px; line-height: 1.6;
}
.bubble:not(.md) { white-space: pre-wrap; }
.message.user .bubble { background: #3b82f6; color: #fff; border-radius: 12px 12px 2px 12px; }
.message.assistant .bubble { background: #f3f4f6; border-radius: 12px 12px 12px 2px; }
/* markdown 样式 */
.bubble.md :deep(p) { margin: 0 0 8px; }
.bubble.md :deep(p:last-child) { margin-bottom: 0; }
.bubble.md :deep(h1),.bubble.md :deep(h2),.bubble.md :deep(h3) { margin: 12px 0 6px; font-size: 15px; }
.bubble.md :deep(ul),.bubble.md :deep(ol) { padding-left: 20px; margin: 6px 0; }
.bubble.md :deep(li) { margin-bottom: 3px; }
.bubble.md :deep(code) {
  background: #e5e7eb; padding: 1px 5px; border-radius: 3px;
  font-family: monospace; font-size: 13px;
}
.bubble.md :deep(pre) {
  background: #1e293b; color: #e2e8f0; padding: 12px;
  border-radius: 6px; overflow-x: auto; margin: 8px 0;
}
.bubble.md :deep(pre code) { background: none; padding: 0; color: inherit; }
.bubble.md :deep(blockquote) {
  border-left: 3px solid #3b82f6; margin: 8px 0;
  padding-left: 10px; color: #555;
}
.bubble.md :deep(table) { border-collapse: collapse; width: 100%; margin: 8px 0; }
.bubble.md :deep(th),.bubble.md :deep(td) { border: 1px solid #d1d5db; padding: 6px 10px; font-size: 13px; }
.bubble.md :deep(th) { background: #f3f4f6; }
.bubble.md :deep(strong) { font-weight: 600; }
.cursor { animation: blink 0.7s infinite; }
@keyframes blink { 0%,100% { opacity: 1; } 50% { opacity: 0; } }
.input-area { padding: 12px; border-top: 1px solid #eee; }
.input-area textarea {
  width: 100%; padding: 8px 12px; border: 1px solid #ddd;
  border-radius: 6px; font-size: 14px; resize: none; font-family: inherit;
}
.input-actions { display: flex; justify-content: space-between; margin-top: 8px; }
.send-btn { padding: 7px 20px; background: #3b82f6; color: #fff; border: none; border-radius: 6px; cursor: pointer; }
.send-btn:disabled { opacity: 0.5; cursor: not-allowed; }
.clear-btn { padding: 7px 14px; background: none; border: 1px solid #ddd; border-radius: 6px; cursor: pointer; font-size: 13px; }
.sources-panel { width: 240px; background: #fff; border-radius: 8px; padding: 16px; overflow-y: auto; }
.sources-panel h4 { font-size: 13px; color: #888; margin-bottom: 12px; }
.source-card { border: 1px solid #eee; border-radius: 6px; padding: 10px; margin-bottom: 8px; }
.source-title { font-size: 13px; font-weight: 600; margin-bottom: 6px; }
.source-chunk { font-size: 12px; color: #555; line-height: 1.5; margin-bottom: 6px; }
.source-score { font-size: 11px; background: #dbeafe; color: #1d4ed8; padding: 1px 6px; border-radius: 8px; }
</style>
