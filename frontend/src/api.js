// frontend/src/api.js
import axios from 'axios'

const http = axios.create({ baseURL: '/api' })

export const api = {
  // 分类
  getFolders: () => http.get('/folders'),
  createFolder: (name, parent_id = null) => http.post('/folders', { name, parent_id }),
  deleteFolder: (id) => http.delete(`/folders/${id}`),

  // 标签
  getTags: () => http.get('/tags'),
  createTag: (name) => http.post('/tags', { name }),
  deleteTag: (id) => http.delete(`/tags/${id}`),

  // 文档
  getDocuments: (folder_id = null) => http.get('/knowledge', { params: folder_id ? { folder_id } : {} }),
  ingestPaste: (title, content) => http.post('/knowledge/paste', { title, content }),
  ingestFilePath: (path, title = null) => http.post('/knowledge/file-path', { path, title }),
  ingestFolderPath: (path) => http.post('/knowledge/folder-path', { path }),
  ingestUpload: (file) => {
    const fd = new FormData()
    fd.append('file', file)
    return http.post('/knowledge/upload', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
  },
  ingestWeb: (title, content) => http.post('/knowledge/web', { title, content }),
  deleteDocument: (id) => http.delete(`/knowledge/${id}`),
  addDocToFolder: (doc_id, folder_id) => http.post(`/knowledge/${doc_id}/folders/${folder_id}`),
  removeDocFromFolder: (doc_id, folder_id) => http.delete(`/knowledge/${doc_id}/folders/${folder_id}`),

  // 搜索
  search: (query, folder_id = null, top_k = 5) =>
    http.post('/search', { query, folder_id, top_k }),

  // 对话（引用来源）
  getChatSources: (message, history = [], folder_id = null) =>
    http.post('/chat/sources', { message, history, folder_id }),

  // 对话流式（返回 fetch response，不用 axios）
  chatStream: async (message, history = [], folder_id = null) => {
    const res = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, history, folder_id })
    })
    return res
  },

  // 文件浏览器
  browseFile: () => http.post('/browse/file'),
  browseFolder: () => http.post('/browse/folder'),

  // 文档推荐标签/分类（不写库）
  suggestMeta: (doc_id) => http.post(`/knowledge/${doc_id}/suggest`),
  // 批量写标签/分类
  updateMeta: (doc_id, payload) => http.post(`/knowledge/${doc_id}/meta`, payload),

  // LLM 连接测试
  testLLM: (cfg) => http.post('/llm/test', cfg),
}
