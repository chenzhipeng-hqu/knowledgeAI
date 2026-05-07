// browser_extension/popup.js
const API_BASE = 'http://localhost:8000/api'

let fullContent = ''

document.addEventListener('DOMContentLoaded', async () => {
  // 获取当前 tab 并提取正文
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true })

  chrome.tabs.sendMessage(tab.id, { action: 'extract' }, (response) => {
    if (chrome.runtime.lastError || !response) {
      document.getElementById('preview').textContent = '无法提取页面内容'
      document.getElementById('title').value = tab.title || ''
      document.getElementById('saveBtn').disabled = false
      return
    }
    document.getElementById('title').value = response.title || tab.title || ''
    fullContent = response.content || ''
    document.getElementById('preview').textContent = fullContent.slice(0, 300)
    document.getElementById('saveBtn').disabled = false
  })

  // 加载分类列表
  try {
    const res = await fetch(`${API_BASE}/folders`)
    if (res.ok) {
      const folders = await res.json()
      const select = document.getElementById('folder')
      flattenFolders(folders, 0).forEach(({ id, label }) => {
        const opt = document.createElement('option')
        opt.value = id
        opt.textContent = label
        select.appendChild(opt)
      })
    }
  } catch (_) {
    // 后端不可达时分类下拉只有"不分类"，不阻止保存
  }

  document.getElementById('saveBtn').addEventListener('click', saveToKnowledge)
})

function flattenFolders(folders, depth) {
  const result = []
  for (const f of folders) {
    result.push({ id: f.id, label: '　'.repeat(depth) + f.name })
    if (f.children && f.children.length) {
      result.push(...flattenFolders(f.children, depth + 1))
    }
  }
  return result
}

async function saveToKnowledge() {
  const title = document.getElementById('title').value.trim()
  const folder_id = document.getElementById('folder').value || null
  const status = document.getElementById('status')
  const btn = document.getElementById('saveBtn')

  if (!title) {
    status.textContent = '请填写标题'
    status.className = 'status err'
    return
  }

  btn.disabled = true
  status.textContent = '保存中…'
  status.className = 'status'

  try {
    const res = await fetch(`${API_BASE}/knowledge/web`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title, content: fullContent, folder_id })
    })
    if (res.ok) {
      status.textContent = '✅ 已保存'
      status.className = 'status ok'
      setTimeout(() => window.close(), 2000)
    } else {
      const err = await res.json().catch(() => ({}))
      status.textContent = `❌ 保存失败：${err.detail || res.status}`
      status.className = 'status err'
      btn.disabled = false
    }
  } catch (_) {
    status.textContent = '❌ 无法连接后端，请确认知识库已启动'
    status.className = 'status err'
    btn.disabled = false
  }
}
