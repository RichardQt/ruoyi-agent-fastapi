export const CHUNK_METHOD_OPTIONS = [
  {
    value: 'naive',
    labelKey: 'knowledgeBase.chunkMethods.naive',
    descKey: 'knowledgeBase.chunkMethodDescs.naive',
    supportedExtensions: ['pdf', 'xlsx', 'xls', 'doc', 'docx', 'txt', 'md', 'markdown', 'csv'],
  },
  {
    value: 'manual',
    labelKey: 'knowledgeBase.chunkMethods.manual',
    descKey: 'knowledgeBase.chunkMethodDescs.manual',
    supportedExtensions: ['pdf', 'doc', 'docx'],
  },
  {
    value: 'qa',
    labelKey: 'knowledgeBase.chunkMethods.qa',
    descKey: 'knowledgeBase.chunkMethodDescs.qa',
    supportedExtensions: ['xlsx', 'xls', 'csv', 'txt', 'pdf', 'md', 'markdown', 'doc', 'docx'],
  },
  {
    value: 'table',
    labelKey: 'knowledgeBase.chunkMethods.table',
    descKey: 'knowledgeBase.chunkMethodDescs.table',
    supportedExtensions: ['xlsx', 'xls', 'txt', 'csv'],
  },
  {
    value: 'paper',
    labelKey: 'knowledgeBase.chunkMethods.paper',
    descKey: 'knowledgeBase.chunkMethodDescs.paper',
    supportedExtensions: ['pdf'],
  },
  {
    value: 'book',
    labelKey: 'knowledgeBase.chunkMethods.book',
    descKey: 'knowledgeBase.chunkMethodDescs.book',
    supportedExtensions: ['doc', 'docx', 'pdf', 'txt'],
  },
  {
    value: 'laws',
    labelKey: 'knowledgeBase.chunkMethods.laws',
    descKey: 'knowledgeBase.chunkMethodDescs.laws',
    supportedExtensions: ['doc', 'docx', 'pdf', 'txt'],
  },
  {
    value: 'presentation',
    labelKey: 'knowledgeBase.chunkMethods.presentation',
    descKey: 'knowledgeBase.chunkMethodDescs.presentation',
    supportedExtensions: ['ppt', 'pptx', 'pdf'],
  },
  {
    value: 'picture',
    labelKey: 'knowledgeBase.chunkMethods.picture',
    descKey: 'knowledgeBase.chunkMethodDescs.picture',
    supportedExtensions: ['png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp', 'tif', 'tiff'],
  },
  {
    value: 'one',
    labelKey: 'knowledgeBase.chunkMethods.one',
    descKey: 'knowledgeBase.chunkMethodDescs.one',
    supportedExtensions: ['doc', 'docx', 'pdf', 'txt'],
  },
  {
    value: 'knowledge_graph',
    labelKey: 'knowledgeBase.chunkMethods.knowledgeGraph',
    descKey: 'knowledgeBase.chunkMethodDescs.knowledgeGraph',
    supportedExtensions: null,
  },
  {
    value: 'email',
    labelKey: 'knowledgeBase.chunkMethods.email',
    descKey: 'knowledgeBase.chunkMethodDescs.email',
    supportedExtensions: ['eml'],
  },
  {
    value: 'tag',
    labelKey: 'knowledgeBase.chunkMethods.tag',
    descKey: 'knowledgeBase.chunkMethodDescs.tag',
    supportedExtensions: ['xlsx', 'xls', 'csv', 'txt'],
  },
]

const KNOWN_CHUNK_EXTENSIONS = new Set(
  CHUNK_METHOD_OPTIONS.flatMap((opt) => opt.supportedExtensions || [])
)

export function getNormalizedFileExtension(name, suffix = '') {
  const rawSuffix = String(suffix || '')
    .trim()
    .replace(/^\./, '')
    .toLowerCase()
  if (rawSuffix) return rawSuffix
  const filename = String(name || '').trim()
  const dot = filename.lastIndexOf('.')
  if (dot > 0 && dot < filename.length - 1) {
    return filename
      .slice(dot + 1)
      .trim()
      .toLowerCase()
  }
  return ''
}

export function getSupportedChunkMethodOptions(name, suffix = '') {
  const ext = getNormalizedFileExtension(name, suffix)
  if (!ext || !KNOWN_CHUNK_EXTENSIONS.has(ext)) {
    return CHUNK_METHOD_OPTIONS
  }
  return CHUNK_METHOD_OPTIONS.filter(
    (opt) => opt.supportedExtensions === null || opt.supportedExtensions.includes(ext)
  )
}

export function getChunkMethodOption(value) {
  const key = String(value || '')
    .trim()
    .toLowerCase()
  if (!key) return null
  return CHUNK_METHOD_OPTIONS.find((opt) => opt.value === key) || null
}

export const DOCUMENT_STATUS_OPTIONS = [
  { value: '', labelKey: 'knowledgeBase.docStatus.all' },
  { value: 'UNSTART', labelKey: 'knowledgeBase.docStatus.unstart' },
  { value: 'RUNNING', labelKey: 'knowledgeBase.docStatus.running' },
  { value: 'DONE', labelKey: 'knowledgeBase.docStatus.done' },
  { value: 'CANCEL', labelKey: 'knowledgeBase.docStatus.cancel' },
  { value: 'FAIL', labelKey: 'knowledgeBase.docStatus.fail' },
]

const RUN_STATUS_META = {
  UNSTART: { key: 'unstart', tone: 'info', isRunning: false },
  0: { key: 'unstart', tone: 'info', isRunning: false },
  RUNNING: { key: 'running', tone: 'primary', isRunning: true },
  1: { key: 'running', tone: 'primary', isRunning: true },
  CANCEL: { key: 'cancel', tone: 'warning', isRunning: false },
  2: { key: 'cancel', tone: 'warning', isRunning: false },
  DONE: { key: 'done', tone: 'success', isRunning: false },
  3: { key: 'done', tone: 'success', isRunning: false },
  FAIL: { key: 'fail', tone: 'danger', isRunning: false },
  4: { key: 'fail', tone: 'danger', isRunning: false },
}

export function normalizeRunStatus(run) {
  const key = String(run ?? 'UNSTART')
    .trim()
    .toUpperCase()
  return RUN_STATUS_META[key] || { key: 'unstart', tone: 'info', isRunning: false }
}

export function formatBytes(bytes) {
  const n = Number(bytes)
  if (!Number.isFinite(n) || n <= 0) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  const idx = Math.min(units.length - 1, Math.floor(Math.log(n) / Math.log(1024)))
  const value = n / 1024 ** idx
  return `${value >= 100 || idx === 0 ? Math.round(value) : value.toFixed(1)} ${units[idx]}`
}

export function formatCount(value) {
  const n = Number(value)
  if (!Number.isFinite(n) || n < 0) return '0'
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`
  if (n >= 10_000) return `${(n / 1_000).toFixed(1)}K`
  return n.toLocaleString()
}

export function formatPercent(progress) {
  const n = Number(progress)
  if (!Number.isFinite(n) || n <= 0) return 0
  const scaled = n <= 1 ? n * 100 : n
  return Math.max(0, Math.min(100, Math.round(scaled)))
}

export function extractLatestProgressLine(progressMsg) {
  if (!progressMsg) return ''
  const lines = String(progressMsg)
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)
  return lines.length > 0 ? lines[lines.length - 1] : ''
}

export function computeSmoothProgress(currentDisplay, realPercent, { maxCap = 92 } = {}) {
  const real = Math.max(0, Math.min(100, Number(realPercent) || 0))
  if (real >= 100) return 100
  const current = Math.max(0, Math.min(maxCap, Number(currentDisplay) || 0))
  const cappedReal = Math.min(maxCap, real)
  if (cappedReal > current) return cappedReal
  const base = Math.max(current, cappedReal)
  if (base >= maxCap) return maxCap
  return Math.min(maxCap, base + Math.max(0.6, (maxCap - base) * 0.06))
}

export function formatScore(score) {
  if (score === null || score === undefined || score === '') return '—'
  const n = Number(score)
  if (!Number.isFinite(n)) return '—'
  return `${(n * 100).toFixed(1)}%`
}

export function formatDateTime(value) {
  if (!value) return '—'
  const text = String(value).trim()
  if (!text) return '—'
  if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(text)) {
    return text.replace('T', ' ').slice(0, 19)
  }
  const date = new Date(text)
  if (Number.isNaN(date.getTime())) return text
  const pad = (v) => String(v).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`
}

export function formatDurationSeconds(seconds) {
  const n = Number(seconds)
  if (!Number.isFinite(n) || n <= 0) return '—'
  if (n < 60) return `${n.toFixed(1)}s`
  const mins = Math.floor(n / 60)
  const rem = Math.round(n % 60)
  return `${mins}m ${rem}s`
}

export function getFileExtension(name, suffix = '') {
  const raw = String(suffix || '')
    .trim()
    .replace(/^\./, '')
  if (raw) return raw.toUpperCase().slice(0, 6)
  const filename = String(name || '')
  const dot = filename.lastIndexOf('.')
  if (dot > 0 && dot < filename.length - 1) {
    return filename
      .slice(dot + 1)
      .toUpperCase()
      .slice(0, 6)
  }
  return 'FILE'
}

export function extractErrorMessage(error, fallback = '') {
  if (!error) return fallback
  if (typeof error === 'string') return error
  const resp = error.response?.data
  if (resp) {
    if (typeof resp.msg === 'string' && resp.msg.trim()) return resp.msg.trim()
    if (typeof resp.detail === 'string' && resp.detail.trim()) return resp.detail.trim()
    if (resp.detail && typeof resp.detail.message === 'string') return resp.detail.message.trim()
    if (typeof resp.message === 'string' && resp.message.trim()) return resp.message.trim()
  }
  if (typeof error.message === 'string' && error.message.trim()) return error.message.trim()
  return fallback
}
