<!-- frontend/src/App.vue -->
<template>
  <div class="app">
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
import { onMounted } from 'vue'
import { useStore } from './store'
import Sidebar from './components/Sidebar.vue'
import TopBar from './components/TopBar.vue'
import SearchView from './components/SearchView.vue'
import DocView from './components/DocView.vue'
import ChatView from './components/ChatView.vue'
import SettingsView from './components/SettingsView.vue'

const store = useStore()
onMounted(() => store.loadFolders())
</script>

<style>
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: system-ui, sans-serif; background: #f5f5f5; color: #222; }
.app { display: flex; height: 100vh; overflow: hidden; }
.main { flex: 1; display: flex; flex-direction: column; overflow: hidden; }
.content { flex: 1; overflow-y: auto; padding: 16px; }
</style>
