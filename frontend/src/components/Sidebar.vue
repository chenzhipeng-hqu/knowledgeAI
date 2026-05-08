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

    <!-- 文档树：分类 + 各分类下的文档 + 未分类 -->
    <div class="doc-tree">
      <!-- 各分类及其文档 -->
      <div v-for="folder in store.folders" :key="folder.id" class="folder-group">
        <div class="folder-row"
          :class="{ active: store.selectedFolderId === folder.id }"
          @click="toggleFolder(folder.id)">
          <span class="arrow">{{ openFolders.has(folder.id) ? '▾' : '▸' }}</span>
          <span class="folder-icon">📁</span>
          <span class="folder-name">{{ folder.name }}</span>
          <span class="badge">{{ docsInFolder(folder.id).length }}</span>
          <button class="del-btn" @click.stop="deleteFolder(folder.id)">×</button>
        </div>
        <div v-if="openFolders.has(folder.id)" class="folder-docs">
          <div v-if="docsInFolder(folder.id).length === 0" class="doc-empty">空</div>
          <div v-for="doc in docsInFolder(folder.id)" :key="doc.id"
            class="doc-item"
            :class="{ active: store.selectedDoc?.id === doc.id }"
            @click="store.selectDoc(doc)">
            <span class="doc-icon">{{ docIcon(doc.source_path) }}</span>
            <span class="doc-name">{{ doc.title }}</span>
          </div>
        </div>
      </div>

      <!-- 未分类 -->
      <div class="folder-group">
        <div class="folder-row" :class="{ active: showUncategorized }" @click="showUncategorized = !showUncategorized">
          <span class="arrow">{{ showUncategorized ? '▾' : '▸' }}</span>
          <span class="folder-icon">📂</span>
          <span class="folder-name">未分类</span>
          <span class="badge">{{ uncategorizedDocs.length }}</span>
        </div>
        <div v-if="showUncategorized" class="folder-docs">
          <div v-if="uncategorizedDocs.length === 0" class="doc-empty">空</div>
          <div v-for="doc in uncategorizedDocs" :key="doc.id"
            class="doc-item"
            :class="{ active: store.selectedDoc?.id === doc.id }"
            @click="store.selectDoc(doc)">
            <span class="doc-icon">{{ docIcon(doc.source_path) }}</span>
            <span class="doc-name">{{ doc.title }}</span>
          </div>
        </div>
      </div>
    </div>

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
import { ref, computed } from 'vue'
import { useStore } from '../store'
import { api } from '../api'

const store = useStore()
const query = ref('')
const showAddFolder = ref(false)
const newFolderName = ref('')
const openFolders = ref(new Set())
const showUncategorized = ref(true)

function toggleFolder(id) {
  if (openFolders.value.has(id)) {
    openFolders.value.delete(id)
  } else {
    openFolders.value.add(id)
  }
  openFolders.value = new Set(openFolders.value)
}

function docsInFolder(folderId) {
  return store.documents.filter(d => d.folders?.includes(
    store.folders.find(f => f.id === folderId)?.name
  ))
}

const uncategorizedDocs = computed(() =>
  store.documents.filter(d => !d.folders || d.folders.length === 0)
)

function docIcon(sourcePath) {
  if (sourcePath === 'paste') return '📝'
  if (sourcePath === 'web') return '🌐'
  const ext = sourcePath?.split('.').pop()?.toLowerCase()
  if (ext === 'pdf') return '📄'
  if (['doc', 'docx'].includes(ext)) return '📃'
  if (['jpg', 'jpeg', 'png', 'webp'].includes(ext)) return '🖼️'
  return '📁'
}

async function addFolder() {
  if (!newFolderName.value.trim()) return
  await api.createFolder(newFolderName.value.trim())
  newFolderName.value = ''
  showAddFolder.value = false
  await store.loadFolders()
}

async function deleteFolder(id) {
  if (!confirm('删除该分类？')) return
  await api.deleteFolder(id)
  openFolders.value.delete(id)
  openFolders.value = new Set(openFolders.value)
  await store.loadFolders()
}
</script>

<style scoped>
.sidebar {
  width: 220px; background: #fff; border-right: 1px solid #e5e5e5;
  display: flex; flex-direction: column; overflow: hidden; padding: 12px 8px;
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
.doc-tree { flex: 1; overflow-y: auto; min-height: 0; }
.folder-group { margin-bottom: 2px; }
.folder-row {
  display: flex; align-items: center; gap: 4px;
  padding: 5px 6px; border-radius: 6px; cursor: pointer; font-size: 13px;
}
.folder-row:hover { background: #e8e8e8; }
.folder-row.active { background: #dbeafe; }
.arrow { font-size: 10px; color: #999; width: 10px; flex-shrink: 0; }
.folder-icon { flex-shrink: 0; }
.folder-name { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.badge {
  font-size: 11px; color: #888; background: #f0f0f0;
  border-radius: 10px; padding: 0 5px; flex-shrink: 0;
}
.del-btn {
  display: none; background: none; border: none;
  cursor: pointer; color: #999; font-size: 14px;
}
.folder-row:hover .del-btn { display: block; }
.folder-docs { padding-left: 16px; }
.doc-item {
  display: flex; align-items: center; gap: 5px;
  padding: 4px 8px; border-radius: 6px; cursor: pointer; font-size: 12px; color: #444;
}
.doc-item:hover { background: #e8e8e8; }
.doc-item.active { background: #dbeafe; color: #1d4ed8; }
.doc-icon { flex-shrink: 0; font-size: 12px; }
.doc-name { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.doc-empty { font-size: 12px; color: #bbb; padding: 3px 8px; }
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
</style>
