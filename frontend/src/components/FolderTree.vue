<!-- frontend/src/components/FolderTree.vue -->
<template>
  <ul class="folder-tree">
    <li v-for="folder in folders" :key="folder.id">
      <div
        class="folder-item"
        :class="{ active: store.selectedFolderId === folder.id }"
        @click="store.selectFolder(folder.id)"
      >
        <span class="folder-icon">📁</span>
        <span class="folder-name">{{ folder.name }}</span>
        <button class="del-btn" @click.stop="deleteFolder(folder.id)">×</button>
      </div>
      <FolderTree v-if="folder.children?.length" :folders="folder.children" />
    </li>
  </ul>
</template>

<script setup>
import { useStore } from '../store'
import { api } from '../api'

const props = defineProps({ folders: Array })
const store = useStore()

async function deleteFolder(id) {
  if (!confirm('删除该分类？')) return
  await api.deleteFolder(id)
  await store.loadFolders()
}
</script>

<style scoped>
.folder-tree { list-style: none; padding-left: 12px; }
.folder-item {
  display: flex; align-items: center; gap: 6px;
  padding: 5px 8px; border-radius: 6px; cursor: pointer;
}
.folder-item:hover { background: #e8e8e8; }
.folder-item.active { background: #dbeafe; }
.folder-name { flex: 1; font-size: 13px; }
.del-btn {
  display: none; background: none; border: none;
  cursor: pointer; color: #999; font-size: 14px;
}
.folder-item:hover .del-btn { display: block; }
</style>
