<!-- frontend/src/components/SearchView.vue -->
<template>
  <div class="search-view">
    <!-- 无搜索词时展示文档列表 -->
    <div v-if="!store.searchQuery">
      <div class="list-header">
        <h2 class="result-title">
          {{ store.selectedFolderId ? '分类文档' : '全部文档' }}
          <span class="doc-count">{{ store.documents.length }} 篇</span>
        </h2>
        <div class="bulk-actions" v-if="store.documents.length > 0">
          <label class="select-all">
            <input type="checkbox" :checked="allSelected" :indeterminate.prop="someSelected" @change="toggleSelectAll" />
            全选
          </label>
          <button v-if="selected.size > 0" class="del-btn" @click="bulkDelete">
            🗑️ 删除已选 ({{ selected.size }})
          </button>
        </div>
      </div>
      <div v-if="store.documents.length === 0" class="empty">
        <p>还没有文档，点击右上角「＋ 添加」开始添加</p>
      </div>
      <div v-for="doc in store.documents" :key="doc.id"
        class="result-card" :class="{ selected: selected.has(doc.id) }"
        @click.exact="store.selectDoc(doc)">
        <input type="checkbox" class="doc-check" :checked="selected.has(doc.id)"
          @click.stop @change="toggleSelect(doc.id)" />
        <div class="card-body">
          <div class="card-header">
            <span class="doc-title">{{ doc.title }}</span>
            <span v-if="doc.folders?.length" class="doc-folders">📁 {{ doc.folders.join(' / ') }}</span>
          </div>
          <span class="source-path">{{ doc.source_path }}</span>
        </div>
      </div>
    </div>

    <div v-else-if="store.loading" class="loading">搜索中…</div>

    <div v-else-if="store.searchResults.length === 0" class="empty">
      <p>没有找到与「{{ store.searchQuery }}」相关的内容</p>
    </div>

    <div v-else>
      <h2 class="result-title">「{{ store.searchQuery }}」的搜索结果</h2>
      <div v-for="item in store.searchResults" :key="item.chunk_content"
        class="result-card" @click="openDoc(item)">
        <div class="card-header">
          <span class="doc-title">{{ item.doc_title }}</span>
          <span class="score">{{ Math.round(item.score * 100) }}%</span>
        </div>
        <p class="chunk-content">{{ item.chunk_content }}</p>
        <span class="source-path">{{ item.source_path }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useStore } from '../store'
import { api } from '../api'

const store = useStore()
const selected = ref(new Set())

const allSelected = computed(() => store.documents.length > 0 && selected.value.size === store.documents.length)
const someSelected = computed(() => selected.value.size > 0 && selected.value.size < store.documents.length)

function toggleSelect(id) {
  const s = new Set(selected.value)
  if (s.has(id)) s.delete(id)
  else s.add(id)
  selected.value = s
}

function toggleSelectAll() {
  if (allSelected.value) {
    selected.value = new Set()
  } else {
    selected.value = new Set(store.documents.map(d => d.id))
  }
}

async function bulkDelete() {
  if (!confirm(`确认删除选中的 ${selected.value.size} 篇文档？此操作不可恢复。`)) return
  const ids = [...selected.value]
  await Promise.all(ids.map(id => api.deleteDocument(id)))
  selected.value = new Set()
  await store.loadDocuments()
}

async function openDoc(item) {
  const res = await api.getDocuments()
  const doc = res.data.find(d => d.id === item.doc_id)
  if (doc) store.selectDoc(doc)
}
</script>

<style scoped>
.search-view { max-width: 800px; }
.empty, .loading { color: #888; padding: 40px 0; text-align: center; }
.list-header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 16px; }
.result-title { font-size: 15px; color: #555; margin: 0; }
.bulk-actions { display: flex; align-items: center; gap: 10px; }
.select-all { display: flex; align-items: center; gap: 4px; font-size: 13px; color: #555; cursor: pointer; }
.del-btn {
  padding: 5px 12px; background: #fee2e2; color: #dc2626;
  border: 1px solid #fca5a5; border-radius: 6px; cursor: pointer; font-size: 13px;
}
.del-btn:hover { background: #fecaca; }
.result-card {
  background: #fff; border: 1px solid #e5e5e5; border-radius: 8px;
  padding: 12px 16px; margin-bottom: 10px; cursor: pointer;
  display: flex; align-items: flex-start; gap: 10px;
}
.result-card:hover { border-color: #3b82f6; }
.result-card.selected { border-color: #3b82f6; background: #eff6ff; }
.doc-check { margin-top: 3px; flex-shrink: 0; cursor: pointer; width: 15px; height: 15px; }
.card-body { flex: 1; min-width: 0; }
.card-header { display: flex; justify-content: space-between; margin-bottom: 6px; }
.doc-title { font-weight: 600; font-size: 14px; }
.score { font-size: 12px; color: #3b82f6; background: #dbeafe; padding: 2px 8px; border-radius: 10px; }
.chunk-content { font-size: 13px; color: #444; line-height: 1.6; margin-bottom: 8px; }
.source-path { font-size: 11px; color: #aaa; }
.doc-count { font-size: 13px; color: #aaa; font-weight: 400; margin-left: 8px; }
.doc-folders { font-size: 12px; color: #3b82f6; }
</style>
