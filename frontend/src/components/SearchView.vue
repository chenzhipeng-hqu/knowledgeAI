<!-- frontend/src/components/SearchView.vue -->
<template>
  <div class="search-view">
    <div v-if="!store.searchQuery" class="empty">
      <p>在左侧搜索框输入关键词，开始检索知识库</p>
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
import { useStore } from '../store'
import { api } from '../api'

const store = useStore()

async function openDoc(item) {
  const res = await api.getDocuments()
  const doc = res.data.find(d => d.id === item.doc_id)
  if (doc) store.selectDoc(doc)
}
</script>

<style scoped>
.search-view { max-width: 800px; }
.empty, .loading { color: #888; padding: 40px 0; text-align: center; }
.result-title { font-size: 15px; color: #555; margin-bottom: 16px; }
.result-card {
  background: #fff; border: 1px solid #e5e5e5; border-radius: 8px;
  padding: 14px 16px; margin-bottom: 12px; cursor: pointer;
}
.result-card:hover { border-color: #3b82f6; }
.card-header { display: flex; justify-content: space-between; margin-bottom: 8px; }
.doc-title { font-weight: 600; font-size: 14px; }
.score { font-size: 12px; color: #3b82f6; background: #dbeafe; padding: 2px 8px; border-radius: 10px; }
.chunk-content { font-size: 13px; color: #444; line-height: 1.6; margin-bottom: 8px; }
.source-path { font-size: 11px; color: #aaa; }
</style>
