// frontend/src/store.js
import { defineStore } from 'pinia'
import { api } from './api'

export const useStore = defineStore('main', {
  state: () => ({
    // 当前视图: 'search' | 'doc' | 'chat' | 'settings'
    view: 'search',
    // 分类
    folders: [],
    selectedFolderId: null,
    // 文档
    documents: [],
    selectedDoc: null,
    // 搜索
    searchQuery: '',
    searchResults: [],
    // 对话
    chatHistory: [],
    chatSources: [],
    // 状态
    loading: false,
    indexStatus: 'synced', // 'synced' | 'indexing'
  }),

  actions: {
    async loadFolders() {
      const res = await api.getFolders()
      this.folders = res.data
    },

    async loadDocuments() {
      const res = await api.getDocuments(this.selectedFolderId)
      this.documents = res.data
    },

    selectFolder(id) {
      this.selectedFolderId = id
      this.searchQuery = ''
      this.searchResults = []
      this.view = 'search'
      this.loadDocuments()
    },

    selectDoc(doc) {
      this.selectedDoc = doc
      this.view = 'doc'
    },

    async search(query) {
      if (!query.trim()) return
      this.searchQuery = query
      this.loading = true
      try {
        const res = await api.search(query, this.selectedFolderId)
        this.searchResults = res.data
        this.view = 'search'
      } finally {
        this.loading = false
      }
    },

    clearChat() {
      this.chatHistory = []
      this.chatSources = []
    }
  }
})
