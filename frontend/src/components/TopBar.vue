<!-- frontend/src/components/TopBar.vue -->
<template>
  <header class="topbar">
    <span class="title">🧠 KnowledgeAI</span>
    <div class="actions">
      <button class="add-btn" @click="showIngest = true">＋ 添加</button>
    </div>
  </header>
  <IngestModal v-if="showIngest" @close="showIngest = false" />
</template>

<script setup>
import { ref } from 'vue'
import IngestModal from './IngestModal.vue'

const showIngest = ref(false)
</script>

<style scoped>
.topbar {
  display: flex; align-items: center; justify-content: space-between;
  padding: 12px 20px; background: #fff; border-bottom: 1px solid #e5e5e5;
}
.title { font-size: 15px; font-weight: 600; }
.add-btn {
  padding: 6px 16px; background: #3b82f6; color: #fff;
  border: none; border-radius: 6px; cursor: pointer; font-size: 13px;
}
.add-btn:hover { background: #2563eb; }
</style>
