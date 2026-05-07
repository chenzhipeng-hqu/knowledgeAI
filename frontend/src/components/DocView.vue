<!-- frontend/src/components/DocView.vue -->
<template>
  <div class="doc-view">
    <div v-if="!store.selectedDoc" class="empty">未选择文档</div>
    <div v-else class="doc-layout">
      <div class="doc-content">
        <div class="doc-header">
          <h2>{{ store.selectedDoc.title }}</h2>
          <button class="back-btn" @click="store.view = 'search'">← 返回</button>
        </div>
        <pre class="doc-body">{{ store.selectedDoc.source_path }}</pre>
      </div>
      <div class="doc-meta">
        <h4>元数据</h4>
        <div class="meta-item">
          <label>来源路径</label>
          <span>{{ store.selectedDoc.source_path }}</span>
        </div>
        <div class="meta-item" v-if="store.selectedDoc.tags?.length">
          <label>标签</label>
          <div class="tags">
            <span v-for="tag in store.selectedDoc.tags" :key="tag" class="tag">{{ tag }}</span>
          </div>
        </div>
        <div class="meta-item" v-if="store.selectedDoc.folders?.length">
          <label>分类</label>
          <div class="tags">
            <span v-for="f in store.selectedDoc.folders" :key="f" class="tag folder-tag">{{ f }}</span>
          </div>
        </div>
        <button class="delete-btn" @click="deleteDoc">删除文档</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { useStore } from '../store'
import { api } from '../api'

const store = useStore()

async function deleteDoc() {
  if (!confirm('确认删除该文档？')) return
  await api.deleteDocument(store.selectedDoc.id)
  store.selectedDoc = null
  store.view = 'search'
  store.loadDocuments()
}
</script>

<style scoped>
.doc-view { height: 100%; }
.empty { color: #888; padding: 40px; text-align: center; }
.doc-layout { display: flex; gap: 16px; height: 100%; }
.doc-content { flex: 1; background: #fff; border-radius: 8px; padding: 20px; overflow-y: auto; }
.doc-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }
.doc-header h2 { font-size: 16px; }
.back-btn { padding: 5px 12px; border: 1px solid #ddd; border-radius: 6px; cursor: pointer; background: none; font-size: 13px; }
.doc-body { white-space: pre-wrap; font-size: 13px; line-height: 1.7; color: #444; font-family: inherit; }
.doc-meta { width: 220px; background: #fff; border-radius: 8px; padding: 16px; }
.doc-meta h4 { font-size: 13px; color: #888; margin-bottom: 12px; }
.meta-item { margin-bottom: 12px; }
.meta-item label { display: block; font-size: 11px; color: #aaa; margin-bottom: 4px; }
.meta-item span { font-size: 13px; word-break: break-all; }
.tags { display: flex; flex-wrap: wrap; gap: 4px; }
.tag { background: #f0f0f0; padding: 2px 8px; border-radius: 10px; font-size: 12px; }
.folder-tag { background: #dbeafe; color: #1d4ed8; }
.delete-btn {
  margin-top: 16px; width: 100%; padding: 7px;
  background: none; border: 1px solid #fca5a5; color: #dc2626;
  border-radius: 6px; cursor: pointer; font-size: 13px;
}
.delete-btn:hover { background: #fef2f2; }
</style>
