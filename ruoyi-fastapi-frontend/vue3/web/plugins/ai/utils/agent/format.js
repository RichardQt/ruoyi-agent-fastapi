/**
 * 智能体对话的纯格式化工具。
 */

const TIMEZONE_SUFFIX = /(?:Z|[+-]\d{2}:?\d{2})$/i

/**
 * AgentScope 的会话时间是不带时区的 UTC 字符串，补上 Z 后再交给展示层。
 * @param {string | number | Date | null | undefined} value
 * @returns {string | number | Date | null | undefined}
 */
export function ensureUtc(value) {
  if (typeof value !== 'string' || !value || TIMEZONE_SUFFIX.test(value)) {
    return value
  }
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    return `${value}T00:00:00Z`
  }
  return `${value}Z`
}

/**
 * 解析为毫秒时间戳，无法解析时返回 null。
 * @param {string | number | Date | null | undefined} value
 * @returns {number | null}
 */
export function toTimestamp(value) {
  if (value === null || value === undefined || value === '') {
    return null
  }
  if (value instanceof Date) {
    return value.getTime()
  }
  if (typeof value === 'number') {
    return Number.isFinite(value) ? value : null
  }
  const parsed = Date.parse(ensureUtc(value))
  return Number.isNaN(parsed) ? null : parsed
}

/**
 * 将毫秒时长格式化为紧凑的可读文本。
 * @param {number | null | undefined} ms
 * @returns {string}
 */
export function formatDuration(ms) {
  if (!Number.isFinite(ms) || ms < 0) {
    return ''
  }
  if (ms < 1000) {
    return `${Math.round(ms)} ms`
  }
  if (ms < 60_000) {
    return `${(ms / 1000).toFixed(ms < 10_000 ? 1 : 0)} s`
  }
  const minutes = Math.floor(ms / 60_000)
  const seconds = Math.round((ms % 60_000) / 1000)
  return `${minutes}m ${String(seconds).padStart(2, '0')}s`
}

/**
 * 千分位 Token 数。
 * @param {number | null | undefined} value
 * @param {string} locale
 * @returns {string}
 */
export function formatNumber(value, locale = 'zh-CN') {
  if (!Number.isFinite(value)) {
    return '0'
  }
  try {
    return new Intl.NumberFormat(locale).format(value)
  } catch {
    return String(value)
  }
}

/**
 * 尽力美化工具入参；非 JSON 内容原样保留。
 * @param {string} input
 * @returns {string}
 */
export function prettyJson(input) {
  if (!input) {
    return ''
  }
  try {
    return JSON.stringify(JSON.parse(input), null, 2)
  } catch {
    return input
  }
}

/**
 * 将工具结果统一为文本。多模态结果只取文本部分。
 * @param {string | Array<Record<string, unknown>> | null | undefined} output
 * @returns {string}
 */
export function resultToText(output) {
  if (!output) {
    return ''
  }
  if (typeof output === 'string') {
    return output
  }
  if (Array.isArray(output)) {
    return output
      .map((block) => {
        if (!block || typeof block !== 'object') {
          return ''
        }
        if (block.type === 'text') {
          return block.text || ''
        }
        if (block.type === 'data') {
          return `[${block.name || block.source?.media_type || 'data'}]`
        }
        return ''
      })
      .filter(Boolean)
      .join('\n')
  }
  return ''
}

/**
 * 工具状态的展示分类。
 * @param {import('./chatEventReducer.js').ToolBlock} tool
 * @returns {'pending' | 'running' | 'success' | 'error' | 'denied' | 'interrupted'}
 */
export function toolStatus(tool) {
  if (!tool) {
    return 'pending'
  }
  if (['success', 'error', 'denied', 'interrupted'].includes(tool.resultState)) {
    return tool.resultState
  }
  if (tool.awaiting) {
    return 'pending'
  }
  if (tool.finishedAt) {
    return 'running'
  }
  return tool.startedAt ? 'running' : 'pending'
}

/**
 * 生成新会话标题：压缩空白并截断。
 * @param {string} text
 * @param {number} maxLength
 * @returns {string}
 */
export function makeSessionTitle(text, maxLength = 28) {
  const compact = String(text || '')
    .replace(/\s+/g, ' ')
    .trim()
  if (!compact) {
    return ''
  }
  return compact.length > maxLength ? `${compact.slice(0, maxLength)}…` : compact
}
