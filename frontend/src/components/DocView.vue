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

        <!-- 标签区 -->
        <div class="meta-item">
          <label>标签</label>
          <div class="tags">
            <span
              v-for="tag in localTags" :key="tag"
              class="tag tag-removable"
              @click="removeTag(tag)"
              title="点击删除"
            >{{ tag }} ×</span>
          </div>
          <div class="add-row">
            <input
              v-model="newTag"
              placeholder="输入标签，Enter 添加"
              class="add-input"
              @keydown.enter.prevent="addTag"
              @input="filterTagSuggestions"
            />
            <ul v-if="tagSuggestions.length" class="autocomplete">
              <li v-for="s in tagSuggestions" :key="s" @mousedown.prevent="selectTagSugg(s)">{{ s }}</li>
            </ul>
          </div>
          <p v-if="tagError" class="meta-err">{{ tagError }}</p>
        </div>

        <!-- 分类区 -->
        <div class="meta-item">
          <label>分类</label>
          <div class="tags">
            <span
              v-for="f in localFolders" :key="f"
              class="tag folder-tag tag-removable"
              @click="removeFolder(f)"
              title="点击删除"
            >{{ f }} ×</span>
          </div>
          <div class="add-row">
            <select v-model="selectedFolder" @change="addFolderFromSelect" class="add-select">
              <option value="">选择已有分类…</option>
              <option v-for="f in availableFolders" :key="f.id" :value="f.name">{{ f.name }}</option>
            </select>
          </div>
          <div class="add-row">
            <input
              v-model="newFolder"
              placeholder="输入新分类名，Enter 添加"
              class="add-input"
              @keydown.enter.prevent="addFolder"
            />
          </div>
          <p v-if="folderError" class="meta-err">{{ folderError }}</p>
        </div>

        <button class="delete-btn" @click="deleteDoc">删除文档</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, onMounted } from 'vue'
import { useStore } from '../store'
import { api } from '../api'

const store = useStore()

const localTags = ref([])
const localFolders = ref([])
const newTag = ref('')
const newFolder = ref('')
const selectedFolder = ref('')
const tagSuggestions = ref([])
const allTags = ref([])
const availableFolders = ref([])
const tagError = ref('')
const folderError = ref('')

watch(() => store.selectedDoc, (doc) => {
  if (doc) {
    localTags.value = [...(doc.tags || [])]
    localFolders.value = [...(doc.folders || [])]
    tagError.value = ''
    folderError.value = ''
    newTag.value = ''
    newFolder.value = ''
    selectedFolder.value = ''
    tagSuggestions.value = []
  }
}, { immediate: true })

onMounted(async () => {
  try {
    const [tagsRes, foldersRes] = await Promise.all([api.getTags(), api.getFolders()])
    allTags.value = tagsRes.data.map(t => t.name)
    availableFolders.value = flattenFolders(foldersRes.data)
  } catch {}
})

function flattenFolders(folders, result = []) {
  for (const f of folders) {
    result.push({ id: f.id, name: f.name })
    if (f.children?.length) flattenFolders(f.children, result)
  }
  return result
}

function filterTagSuggestions() {
  const q = newTag.value.trim().toLowerCase()
  if (!q) { tagSuggestions.value = []; return }
  tagSuggestions.value = allTags.value
    .filter(t => t.toLowerCase().includes(q) && !localTags.value.includes(t))
    .slice(0, 6)
}

function selectTagSugg(name) {
  newTag.value = name
  tagSuggestions.value = []
  addTag()
}

async function addTag() {
  const name = newTag.value.trim()
  if (!name || localTags.value.includes(name)) { newTag.value = ''; return }
  const prev = [...localTags.value]
  localTags.value.push(name)
  newTag.value = ''
  tagSuggestions.value = []
  try {
    await api.updateMeta(store.selectedDoc.id, { add_tags: [name], remove_tags: [], add_folders: [], remove_folders: [] })
    if (!allTags.value.includes(name)) allTags.value.push(name)
    tagError.value = ''
  } catch {
    localTags.value = prev
    tagError.value = '添加失败，请重试'
    setTimeout(() => { tagError.value = '' }, 2000)
  }
}

async function removeTag(name) {
  const prev = [...localTags.value]
  localTags.value = localTags.value.filter(t => t !== name)
  try {
    await api.updateMeta(store.selectedDoc.id, { add_tags: [], remove_tags: [name], add_folders: [], remove_folders: [] })
    tagError.value = ''
  } catch {
    localTags.value = prev
    tagError.value = '删除失败，请重试'
    setTimeout(() => { tagError.value = '' }, 2000)
  }
}

async function addFolderFromSelect() {
  const name = selectedFolder.value
  selectedFolder.value = ''
  if (!name || localFolders.value.includes(name)) return
  const prev = [...localFolders.value]
  localFolders.value.push(name)
  try {
    await api.updateMeta(store.selectedDoc.id, { add_tags: [], remove_tags: [], add_folders: [name], remove_folders: [] })
    folderError.value = ''
  } catch {
    localFolders.value = prev
    folderError.value = '添加分类失败，请重试'
    setTimeout(() => { folderError.value = '' }, 2000)
  }
}

async function addFolder() {
  const name = newFolder.value.trim()
  if (!name || localFolders.value.includes(name)) { newFolder.value = ''; return }
  const prev = [...localFolders.value]
  localFolders.value.push(name)
  newFolder.value = ''
  try {
    await api.updateMeta(store.selectedDoc.id, { add_tags: [], remove_tags: [], add_folders: [name], remove_folders: [] })
    await store.loadFolders()
    availableFolders.value = flattenFolders(store.folders)
    folderError.value = ''
  } catch {
    localFolders.value = prev
    folderError.value = '添加分类失败，请重试'
    setTimeout(() => { folderError.value = '' }, 2000)
  }
}

async function removeFolder(name) {
  const prev = [...localFolders.value]
  localFolders.value = localFolders.value.filter(f => f !== name)
  try {
    await api.updateMeta(store.selectedDoc.id, { add_tags: [], remove_tags: [], add_folders: [], remove_folders: [name] })
    folderError.value = ''
  } catch {
    localFolders.value = prev
    folderError.value = '删除分类失败，请重试'
    setTimeout(() => { folderError.value = '' }, 2000)
  }
}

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
.doc-meta { width: 220px; background: #fff; border-radius: 8px; padding: 16px; overflow-y: auto; }
.doc-meta h4 { font-size: 13px; color: #888; margin-bottom: 12px; }
.meta-item { margin-bottom: 14px; }
.meta-item label { display: block; font-size: 11px; color: #aaa; margin-bottom: 4px; }
.meta-item span { font-size: 13px; word-break: break-all; }
.tags { display: flex; flex-wrap: wrap; gap: 4px; margin-bottom: 6px; }
.tag { background: #f0f0f0; padding: 2px 8px; border-radius: 10px; font-size: 12px; }
.tag-removable { cursor: pointer; }
.tag-removable:hover { background: #fecaca; color: #dc2626; }
.folder-tag { background: #dbeafe; color: #1d4ed8; }
.folder-tag.tag-removable:hover { background: #fecaca; color: #dc2626; }
.add-row { position: relative; margin-top: 4px; }
.add-input {
  width: 100%; box-sizing: border-box;
  padding: 4px 8px; border: 1px solid #ddd;
  border-radius: 6px; font-size: 12px;
}
.add-select {
  width: 100%; padding: 4px 6px; border: 1px solid #ddd;
  border-radius: 6px; font-size: 12px; background: #fff;
}
.autocomplete {
  position: absolute; top: 100%; left: 0; right: 0;
  background: #fff; border: 1px solid #ddd; border-radius: 6px;
  list-style: none; padding: 0; margin: 2px 0 0; z-index: 10;
  box-shadow: 0 4px 12px rgba(0,0,0,0.1);
}
.autocomplete li {
  padding: 5px 10px; font-size: 12px; cursor: pointer;
}
.autocomplete li:hover { background: #f0f0f0; }
.meta-err { font-size: 11px; color: #dc2626; margin: 2px 0 0; }
.delete-btn {
  margin-top: 16px; width: 100%; padding: 7px;
  background: none; border: 1px solid #fca5a5; color: #dc2626;
  border-radius: 6px; cursor: pointer; font-size: 13px;
}
.delete-btn:hover { background: #fef2f2; }
</style>
