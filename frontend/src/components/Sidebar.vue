<!-- frontend/src/components/Sidebar.vue -->
<template>
  <aside class="sidebar">
    <div class="search-box">
      <input
        v-model="query"
        placeholder="搜索知识库…"
        @keydown.enter="store.search(query)"
      />
      <button @click="store.search(query)">🔍</button>
    </div>

    <div class="folder-header">
      <span>分类</span>
      <button class="add-btn" @click="showAddFolder = true">＋</button>
    </div>

    <div v-if="showAddFolder" class="add-folder-form">
      <input v-model="newFolderName" placeholder="分类名称" @keydown.enter="addFolder" />
      <button @click="addFolder">确定</button>
      <button @click="showAddFolder = false">取消</button>
    </div>

    <div class="folder-all"
      :class="{ active: !store.selectedFolderId }"
      @click="store.selectFolder(null)">
      📚 全部文档
    </div>

    <FolderTree :folders="store.folders" />

    <div class="sidebar-footer">
      <span class="index-status" :class="store.indexStatus">
        {{ store.indexStatus === 'indexing' ? '索引中…' : '已同步' }}
      </span>
      <button @click="store.view = 'settings'">⚙️ 设置</button>
      <button @click="store.view = 'chat'">💬 对话</button>
    </div>
  </aside>
</template>

<script setup>
import { ref } from 'vue'
import { useStore } from '../store'
import { api } from '../api'
import FolderTree from './FolderTree.vue'

const store = useStore()
const query = ref('')
const showAddFolder = ref(false)
const newFolderName = ref('')

async function addFolder() {
  if (!newFolderName.value.trim()) return
  await api.createFolder(newFolderName.value.trim())
  newFolderName.value = ''
  showAddFolder.value = false
  await store.loadFolders()
}
</script>

<style scoped>
.sidebar {
  width: 200px; background: #fff; border-right: 1px solid #e5e5e5;
  display: flex; flex-direction: column; overflow-y: auto; padding: 12px 8px;
}
.search-box { display: flex; gap: 4px; margin-bottom: 12px; }
.search-box input {
  flex: 1; padding: 6px 8px; border: 1px solid #ddd;
  border-radius: 6px; font-size: 13px;
}
.search-box button { padding: 6px 8px; border: none; background: none; cursor: pointer; }
.folder-header {
  display: flex; justify-content: space-between; align-items: center;
  font-size: 12px; color: #888; margin-bottom: 6px; padding: 0 4px;
}
.add-btn { background: none; border: none; cursor: pointer; font-size: 16px; color: #555; }
.add-folder-form { display: flex; flex-direction: column; gap: 4px; margin-bottom: 8px; }
.add-folder-form input { padding: 4px 8px; border: 1px solid #ddd; border-radius: 4px; font-size: 13px; }
.add-folder-form button { padding: 3px 8px; font-size: 12px; cursor: pointer; }
.folder-all {
  padding: 5px 8px; border-radius: 6px; cursor: pointer;
  font-size: 13px; margin-bottom: 4px;
}
.folder-all:hover, .folder-all.active { background: #dbeafe; }
.sidebar-footer {
  margin-top: auto; padding-top: 12px; border-top: 1px solid #eee;
  display: flex; flex-direction: column; gap: 6px;
}
.sidebar-footer button {
  padding: 6px; background: none; border: 1px solid #ddd;
  border-radius: 6px; cursor: pointer; font-size: 13px;
}
.sidebar-footer button:hover { background: #f0f0f0; }
.index-status { font-size: 11px; color: #888; text-align: center; }
.index-status.indexing { color: #f59e0b; }
</style>
