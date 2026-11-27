/**
 * AgentScope 历史消息 → 聊天 UI 消息。
 */
import { createMetrics } from './chatEventReducer.js'
import { resultToText, toTimestamp } from './format.js'

/**
 * @param {Record<string, any>} block
 * @returns {string}
 */
function textOf(block) {
  if (!block || typeof block !== 'object') {
    return ''
  }
  if (block.type === 'text') {
    return block.text || ''
  }
  if (block.type === 'hint') {
    return typeof block.hint === 'string' ? block.hint : ''
  }
  return ''
}

/**
 * 将一条助手消息的 content 数组映射为有序块。
 * 工具调用与同 id 的工具结果合并为一个工具块。
 * @param {Array<Record<string, any>>} content
 * @param {number} startedAt
 * @returns {Array<Record<string, any>>}
 */
export function mapAssistantBlocks(content, startedAt) {
  const blocks = []
  const toolIndex = new Map()
  let order = 0
  for (const raw of Array.isArray(content) ? content : []) {
    if (!raw || typeof raw !== 'object') {
      continue
    }
    if (raw.type === 'thinking') {
      blocks.push({
        kind: 'thinking',
        id: raw.id || `thinking-${order++}`,
        text: raw.thinking || '',
        startedAt: toTimestamp(raw.created_at) ?? startedAt,
        finishedAt: toTimestamp(raw.finished_at),
      })
      continue
    }
    if (raw.type === 'hint') {
      // 运行时 system-reminder 对用户不可见。
      continue
    }
    if (raw.type === 'tool_call') {
      const id = raw.id || `tool-${order++}`
      const existing = blocks.find((block) => block.kind === 'tool' && block.id === id)
      if (existing) {
        existing.name = existing.name || raw.name || ''
        existing.input = raw.input || existing.input
        existing.callFinishedAt = toTimestamp(raw.finished_at)
        existing.awaiting = raw.state === 'asking'
        toolIndex.set(id, existing)
        continue
      }
      const block = {
        kind: 'tool',
        id,
        name: raw.name || '',
        input: raw.input || '',
        startedAt: toTimestamp(raw.created_at) ?? startedAt,
        callFinishedAt: toTimestamp(raw.finished_at),
        awaiting: raw.state === 'asking',
        resultText: '',
        resultState: null,
        resultStartedAt: null,
        finishedAt: null,
        metadata: {},
      }
      toolIndex.set(id, block)
      blocks.push(block)
      continue
    }
    if (raw.type === 'tool_result') {
      const existing = toolIndex.get(raw.id)
      const target =
        existing ||
        blocks.find((block) => block.kind === 'tool' && block.id === raw.id) ||
        (() => {
          const created = {
            kind: 'tool',
            id: raw.id || `tool-${order++}`,
            name: raw.name || '',
            input: '',
            startedAt: toTimestamp(raw.created_at) ?? startedAt,
            callFinishedAt: null,
            awaiting: false,
            resultText: '',
            resultState: null,
            resultStartedAt: null,
            finishedAt: null,
            metadata: {},
          }
          blocks.push(created)
          return created
        })()
      target.resultText = resultToText(raw.output)
      target.resultState = raw.state || 'success'
      target.resultStartedAt = toTimestamp(raw.created_at)
      target.finishedAt = toTimestamp(raw.finished_at)
      target.metadata = raw.metadata || {}
      continue
    }
    if (raw.type === 'text') {
      blocks.push({
        kind: 'text',
        id: raw.id || `text-${order++}`,
        text: raw.text || '',
        startedAt: toTimestamp(raw.created_at) ?? startedAt,
        finishedAt: toTimestamp(raw.finished_at),
      })
    }
  }
  return blocks
}

/**
 * @param {Array<Record<string, any>>} messages
 * @returns {Array<Record<string, any>>}
 */
export function mapHistoryMessages(messages) {
  const result = []
  for (const message of Array.isArray(messages) ? messages : []) {
    if (!message || typeof message !== 'object') {
      continue
    }
    if (message.role === 'system') {
      continue
    }
    const content = Array.isArray(message.content) ? message.content : []
    const startedAt = toTimestamp(message.created_at) ?? Date.now()
    const finishedAt = toTimestamp(message.finished_at)
    if (message.role === 'user') {
      const text = content.map(textOf).filter(Boolean).join('\n\n')
      if (!text) {
        continue
      }
      result.push({
        id: message.id || `user-${result.length}`,
        role: 'user',
        name: '',
        createdAt: message.created_at || null,
        startedAt,
        finishedAt,
        streaming: false,
        finishedReason: null,
        error: null,
        blocks: [
          {
            kind: 'text',
            id: content.find((block) => block.type === 'text')?.id || `user-text-${result.length}`,
            text,
            startedAt,
            finishedAt,
          },
        ],
        metrics: createMetrics(),
      })
      continue
    }

    const blocks = mapAssistantBlocks(content, startedAt)
    if (!blocks.length) {
      continue
    }
    const usage = message.usage || {}
    const metrics = createMetrics()
    metrics.inputTokens = Number(usage.input_tokens) || 0
    metrics.outputTokens = Number(usage.output_tokens) || 0
    metrics.cacheInputTokens = Number(usage.cache_input_tokens) || 0
    metrics.toolCount = blocks.filter((block) => block.kind === 'tool').length
    result.push({
      id: message.id || `assistant-${result.length}`,
      role: 'assistant',
      name: message.name || '',
      createdAt: message.created_at || null,
      startedAt,
      finishedAt,
      streaming: false,
      finishedReason: message.finished_reason || 'completed',
      error: message.error?.message || null,
      blocks,
      metrics,
    })
  }
  return result
}
