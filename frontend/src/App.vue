<!-- frontend/src/App.vue -->
<template>
  <ModelDownloadModal v-if="modelStatus !== 'ready'" :initialDownloading="isDownloading" @dismiss="modelStatus = 'ready'" />
  <div v-else class="app">
    <Sidebar />
    <div class="main">
      <TopBar />
      <div class="content">
        <SettingsView v-if="store.view === 'settings'" />
        <ChatView v-else-if="store.view === 'chat'" />
        <DocView v-else-if="store.view === 'doc'" />
        <SearchView v-else />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useStore } from './store'
import Sidebar from './components/Sidebar.vue'
import TopBar from './components/TopBar.vue'
import SearchView from './components/SearchView.vue'
import DocView from './components/DocView.vue'
import ChatView from './components/ChatView.vue'
import SettingsView from './components/SettingsView.vue'
import ModelDownloadModal from './components/ModelDownloadModal.vue'

const store = useStore()
const modelStatus = ref('checking')  // 'checking' | 'missing' | 'ready'
const isDownloading = ref(false)

onMounted(async () => {
  try {
    const res = await fetch('/api/model/status')
    const data = await res.json()
    if (data.ready) {
      modelStatus.value = 'ready'
      store.loadFolders()
      store.loadDocuments()
    } else {
      isDownloading.value = data.downloading === true
      modelStatus.value = 'missing'
    }
  } catch {
    // Cannot connect to backend — optimistically enter normal UI (dev mode)
    modelStatus.value = 'ready'
    store.loadFolders()
    store.loadDocuments()
  }
})
</script>

<style>
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: system-ui, sans-serif; background: #f5f5f5; color: #222; }
.app { display: flex; height: 100vh; overflow: hidden; }
.main { flex: 1; display: flex; flex-direction: column; overflow: hidden; }
.content { flex: 1; overflow-y: auto; padding: 16px; }
</style>
