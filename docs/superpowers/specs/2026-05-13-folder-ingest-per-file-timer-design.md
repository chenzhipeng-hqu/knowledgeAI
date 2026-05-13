# Per-File Processing Timer in Folder Ingest Log

**Date:** 2026-05-13
**Scope:** Frontend only — `frontend/src/components/IngestModal.vue`

## Problem

The folder ingest log shows each file's status (`[3/10] 处理中…` / `已入库` / `跳过` / `失败`) but provides no indication of how long each file took to process. Users cannot tell whether a file is slow or stuck.

## Goal

Add a MM:SS elapsed timer to each file entry in the log. The timer starts when the file begins processing and freezes when it finishes (done / skip / error), showing the total duration.

## Approach — Global tick ref (Approach A)

### Data model changes

Each entry in `logEntries` gains two optional timestamps:

| Field | Type | Set when |
|---|---|---|
| `startMs` | `number` | `start` event received |
| `endMs` | `number` | `done` / `skip` / `error` event received |

### Reactive tick

```js
const nowMs = ref(Date.now())
let nowMsTimer = null
```

`nowMsTimer` is started inside `submitFolder` just before the fetch begins and cleared in `finally`. It updates `nowMs` every second:

```js
nowMsTimer = setInterval(() => { nowMs.value = Date.now() }, 1000)
```

This single interval drives all live timers reactively.

### Timer display

`logStatusText(entry)` appends a formatted duration after the existing status text:

- If `entry.startMs` is set: compute `ms = (entry.endMs ?? nowMs.value) - entry.startMs`
- Format as `MM:SS` (e.g. `00:42`)
- Append with a space before: `[3/10] 已入库  00:42`
- If no `startMs` (file went directly to skip/error without a start event): no timer shown

Format function:
```js
function fmtTimer(ms) {
  const s = Math.floor(ms / 1000)
  const mm = String(Math.floor(s / 60)).padStart(2, '0')
  const ss = String(s % 60).padStart(2, '0')
  return `${mm}:${ss}`
}
```

### Event handling changes

- `start` event: add `startMs: Date.now()` to the new entry
- `done` / `skip` / `error` events: add `endMs: Date.now()` when updating the entry

### Cleanup

`nowMsTimer` is cleared in the `finally` block of `submitFolder`, same place as `stopTimer()` and `embeddingChunks.value = 0`.

## Constraints

- No backend changes needed.
- No new dependencies.
- `nowMs` only ticks during active folder processing — no persistent background timers.
- Files that arrive as `skip` without a prior `start` event show no timer (harmless, rare edge case).

## Expected output

```
⏳ doc1.pdf          [1/5] 处理中…   00:03
✅ doc2.docx         [2/5] 已入库     00:17
⚠️ doc3.txt          [3/5] 跳过（已存在）  00:00
❌ doc4.xlsx         [4/5] 失败（解析错误）  00:05
```
