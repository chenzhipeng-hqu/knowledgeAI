# Per-File Processing Timer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a live MM:SS elapsed timer to each file entry in the folder ingest log that starts on processing and freezes on completion.

**Architecture:** Single-file frontend change. A global `nowMs` ref is updated by one shared `setInterval` during the folder ingest stream. Each log entry stores `startMs` and `endMs` timestamps; `logStatusText` computes the display string from these. No backend changes required.

**Tech Stack:** Vue 3 Composition API, `ref` reactivity, native `setInterval`/`clearInterval`

---

## Files

| Action | Path |
|---|---|
| Modify | `frontend/src/components/IngestModal.vue` |

No new files. No backend changes.

---

### Task 1: Add `nowMs` reactive ref and `fmtTimer` helper

**Files:**
- Modify: `frontend/src/components/IngestModal.vue` (script section)

- [ ] **Step 1: Add state variables after the existing timer variables**

In [IngestModal.vue](frontend/src/components/IngestModal.vue), find the block at line 282 (`let elapsedTimer = null`). Add two new variables directly after `let progressTimer = null`:

```js
let elapsedTimer = null
let elapsedSeconds = 0
let progressTimer = null
let nowMsTimer = null                     // ← add
const nowMs = ref(Date.now())             // ← add
```

- [ ] **Step 2: Add `fmtTimer` function after `formatTime`**

After the existing `formatTime` function (ends around line 291), add:

```js
function fmtTimer(ms) {
  const s = Math.floor(ms / 1000)
  const mm = String(Math.floor(s / 60)).padStart(2, '0')
  const ss = String(s % 60).padStart(2, '0')
  return `${mm}:${ss}`
}
```

- [ ] **Step 3: Verify the build compiles**

```bash
cd frontend && npm run build 2>&1 | tail -20
```

Expected: exits 0, no syntax errors.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/components/IngestModal.vue
git commit -m "feat: add nowMs ref and fmtTimer helper for per-file timer"
```

---

### Task 2: Start and stop `nowMsTimer` in `submitFolder`

**Files:**
- Modify: `frontend/src/components/IngestModal.vue` — `submitFolder` function

- [ ] **Step 1: Start the tick at the top of `submitFolder`**

Find `submitFolder` (around line 443). After `startTimer()` is called, add the nowMs tick start. The relevant section currently reads:

```js
  logEntries.value = []
  folderScanTotal.value = 0
  startTimer()

  try {
```

Change to:

```js
  logEntries.value = []
  folderScanTotal.value = 0
  startTimer()
  nowMsTimer = setInterval(() => { nowMs.value = Date.now() }, 1000)

  try {
```

- [ ] **Step 2: Stop the tick in the `finally` block**

The `finally` block currently reads:

```js
  } finally {
    stopTimer()
    embeddingChunks.value = 0
    phase.value = 'idle'
  }
```

Change to:

```js
  } finally {
    stopTimer()
    clearInterval(nowMsTimer)
    nowMsTimer = null
    embeddingChunks.value = 0
    phase.value = 'idle'
  }
```

- [ ] **Step 3: Verify build**

```bash
cd frontend && npm run build 2>&1 | tail -20
```

Expected: exits 0.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/components/IngestModal.vue
git commit -m "feat: start/stop nowMsTimer during folder ingest stream"
```

---

### Task 3: Record `startMs` and `endMs` on stream events

**Files:**
- Modify: `frontend/src/components/IngestModal.vue` — SSE event handlers inside `submitFolder`

- [ ] **Step 1: Add `startMs` to the `start` event handler**

Find the `start` event block (around line 483):

```js
        } else if (evt.type === 'start') {
          logEntries.value.push({ file: evt.file, status: 'processing', index: evt.index, total: evt.total })
          await scrollLogToBottom()
```

Change the pushed object to include `startMs`:

```js
        } else if (evt.type === 'start') {
          logEntries.value.push({ file: evt.file, status: 'processing', index: evt.index, total: evt.total, startMs: Date.now() })
          await scrollLogToBottom()
```

- [ ] **Step 2: Add `endMs` to the `done` event handler**

Find the `done` event block (around line 486):

```js
        } else if (evt.type === 'done') {
          const entry = logEntries.value.find(e => e.file === evt.file && e.status === 'processing')
          if (entry) { entry.status = 'done'; entry.index = evt.index; entry.total = evt.total }
          await scrollLogToBottom()
```

Change to:

```js
        } else if (evt.type === 'done') {
          const entry = logEntries.value.find(e => e.file === evt.file && e.status === 'processing')
          if (entry) { entry.status = 'done'; entry.index = evt.index; entry.total = evt.total; entry.endMs = Date.now() }
          await scrollLogToBottom()
```

- [ ] **Step 3: Add `endMs` to the `skip` event handler**

Find the `skip` event block (around line 490):

```js
        } else if (evt.type === 'skip') {
          const entry = logEntries.value.find(e => e.file === evt.file && e.status === 'processing')
          if (entry) { entry.status = 'skip'; entry.reason = evt.reason; entry.index = evt.index; entry.total = evt.total }
          else logEntries.value.push({ file: evt.file, status: 'skip', reason: evt.reason, index: evt.index, total: evt.total })
          await scrollLogToBottom()
```

Change to:

```js
        } else if (evt.type === 'skip') {
          const entry = logEntries.value.find(e => e.file === evt.file && e.status === 'processing')
          if (entry) { entry.status = 'skip'; entry.reason = evt.reason; entry.index = evt.index; entry.total = evt.total; entry.endMs = Date.now() }
          else logEntries.value.push({ file: evt.file, status: 'skip', reason: evt.reason, index: evt.index, total: evt.total })
          await scrollLogToBottom()
```

- [ ] **Step 4: Add `endMs` to the `error` (with file) event handler**

Find the `error` event block with `evt.file` check (around line 495):

```js
        } else if (evt.type === 'error' && evt.file) {
          const entry = logEntries.value.find(e => e.file === evt.file && e.status === 'processing')
          if (entry) { entry.status = 'error'; entry.reason = evt.reason; entry.index = evt.index; entry.total = evt.total }
          else logEntries.value.push({ file: evt.file, status: 'error', reason: evt.reason, index: evt.index, total: evt.total })
          await scrollLogToBottom()
```

Change to:

```js
        } else if (evt.type === 'error' && evt.file) {
          const entry = logEntries.value.find(e => e.file === evt.file && e.status === 'processing')
          if (entry) { entry.status = 'error'; entry.reason = evt.reason; entry.index = evt.index; entry.total = evt.total; entry.endMs = Date.now() }
          else logEntries.value.push({ file: evt.file, status: 'error', reason: evt.reason, index: evt.index, total: evt.total })
          await scrollLogToBottom()
```

- [ ] **Step 5: Verify build**

```bash
cd frontend && npm run build 2>&1 | tail -20
```

Expected: exits 0.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/components/IngestModal.vue
git commit -m "feat: record startMs/endMs timestamps on file log entries"
```

---

### Task 4: Display the timer in `logStatusText`

**Files:**
- Modify: `frontend/src/components/IngestModal.vue` — `logStatusText` function

- [ ] **Step 1: Rewrite `logStatusText` to append the timer**

Find `logStatusText` (around line 212). Currently:

```js
function logStatusText(entry) {
  if (entry.status === 'processing') return `[${entry.index}/${entry.total}] 处理中…`
  if (entry.status === 'done') return `[${entry.index}/${entry.total}] 已入库`
  if (entry.status === 'skip') return `[${entry.index}/${entry.total}] 跳过（${entry.reason || '已存在'}）`
  if (entry.status === 'error') return `[${entry.index}/${entry.total}] 失败（${entry.reason || ''}）`
  return ''
}
```

Replace with:

```js
function logStatusText(entry) {
  const timer = entry.startMs
    ? '  ' + fmtTimer((entry.endMs ?? nowMs.value) - entry.startMs)
    : ''
  if (entry.status === 'processing') return `[${entry.index}/${entry.total}] 处理中…${timer}`
  if (entry.status === 'done') return `[${entry.index}/${entry.total}] 已入库${timer}`
  if (entry.status === 'skip') return `[${entry.index}/${entry.total}] 跳过（${entry.reason || '已存在'}）${timer}`
  if (entry.status === 'error') return `[${entry.index}/${entry.total}] 失败（${entry.reason || ''}）${timer}`
  return ''
}
```

- [ ] **Step 2: Verify build**

```bash
cd frontend && npm run build 2>&1 | tail -20
```

Expected: exits 0.

- [ ] **Step 3: Manual smoke test**

Start the backend and open the app:

```bash
python3 -m backend.main &
cd frontend && npm run dev
```

Open the ingest modal → "文件夹" tab → select a folder with a few files → click "添加文件夹". Observe the log:

- While a file is processing: timer increments each second (`00:01`, `00:02`, …)
- After done/skip/error: timer freezes at final value
- After all files finish and `nowMsTimer` is cleared: frozen values remain unchanged

- [ ] **Step 4: Commit**

```bash
git add frontend/src/components/IngestModal.vue
git commit -m "feat: show per-file elapsed timer MM:SS in folder ingest log"
```

---

## Self-Review

**Spec coverage:**
- ✅ Timer starts when file begins processing (`start` event → `startMs`)
- ✅ Timer freezes when file finishes (`done`/`skip`/`error` → `endMs`)
- ✅ Format is MM:SS via `fmtTimer`
- ✅ Global tick interval drives all timers with single `setInterval`
- ✅ `nowMsTimer` cleared in `finally` (no dangling timers)
- ✅ Files without `startMs` show no timer

**Placeholder scan:** None found.

**Type consistency:** `nowMs` (ref), `nowMsTimer` (null|id), `fmtTimer(ms: number): string`, `entry.startMs` / `entry.endMs` (number|undefined) — consistent across all tasks.
