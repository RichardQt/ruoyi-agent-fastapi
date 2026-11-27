/**
 * AgentScope SSE 事件到聊天消息模型的状态归约器。
 *
 * 该模块不依赖 Vue，可直接在 Node 中测试。所有时间单位均为毫秒。
 *
 * @typedef {{ kind: 'text' | 'thinking', id: string, text: string, startedAt: number, finishedAt: number | null }} TextLikeBlock
 * @typedef {{ kind: 'hint', id: string, text: string, source: string | null }} HintBlock
 * @typedef {{
 *   kind: 'tool', id: string, name: string, input: string,
 *   startedAt: number, callFinishedAt: number | null,
 *   awaiting: boolean, resultText: string,
 *   resultState: 'running' | 'success' | 'error' | 'denied' | 'interrupted' | null,
 *   resultStartedAt: number | null, finishedAt: number | null,
 *   metadata: Record<string, unknown>
 * }} ToolBlock
 * @typedef {{
 *   id: string, role: 'user' | 'assistant', name: string,
 *   createdAt: string | null, startedAt: number, finishedAt: number | null,
 *   streaming: boolean, finishedReason: string | null, error: string | null,
 *   local?: boolean, blocks: Array<TextLikeBlock | HintBlock | ToolBlock>,
 *   metrics: {
 *     modelName: string, modelCalls: number, inputTokens: number,
 *     outputTokens: number, cacheInputTokens: number, toolCount: number
 *   }
 * }} ChatMessage
 * @typedef {{
 *   messages: ChatMessage[], activeReplyId: string | null,
 *   pendingConfirm: { replyId: string, toolCalls: Array<Record<string, unknown>> } | null,
 *   streamError: string | null, lastFinishedReason: string | null
 * }} ChatState
 */

const TERMINAL_TOOL_STATES = new Set(['success', 'error', 'denied', 'interrupted'])

/**
 * @returns {ChatState}
 */
export function createChatState() {
  return {
    messages: [],
    activeReplyId: null,
    pendingConfirm: null,
    streamError: null,
    lastFinishedReason: null,
  }
}

/**
 * @returns {ChatMessage['metrics']}
 */
export function createMetrics() {
  return {
    modelName: '',
    modelCalls: 0,
    inputTokens: 0,
    outputTokens: 0,
    cacheInputTokens: 0,
    toolCount: 0,
  }
}

/**
 * 创建用户消息（本地立即展示，不经 SSE）。
 * @param {string} text
 * @param {{ id?: string, createdAt?: string }} [options]
 * @returns {ChatMessage}
 */
export function createUserMessage(text, options = {}) {
  const now = Date.now()
  return {
    id: options.id || `local-${now}`,
    role: 'user',
    name: '',
    createdAt: options.createdAt || new Date(now).toISOString(),
    startedAt: now,
    finishedAt: now,
    streaming: false,
    finishedReason: null,
    error: null,
    local: true,
    blocks: [
      { kind: 'text', id: `local-text-${now}`, text: text || '', startedAt: now, finishedAt: now },
    ],
    metrics: createMetrics(),
  }
}

/**
 * @param {ChatState} state
 * @param {string} replyId
 * @returns {ChatMessage | undefined}
 */
export function findAssistantMessage(state, replyId) {
  return state.messages.find((message) => message.id === replyId && message.role === 'assistant')
}

/**
 * @param {ChatState} state
 * @param {Record<string, any>} event
 * @returns {ChatMessage}
 */
function ensureAssistantMessage(state, event) {
  const replyId = String(event.reply_id || event.id || `reply-${Date.now()}`)
  let message = findAssistantMessage(state, replyId)
  if (!message) {
    const now = Date.now()
    message = {
      id: replyId,
      role: 'assistant',
      name: event.name || '',
      // 事件时间来自侧车本地时区且不带偏移，展示时统一用浏览器本地时间。
      createdAt: new Date().toISOString(),
      startedAt: now,
      finishedAt: null,
      streaming: true,
      finishedReason: null,
      error: null,
      blocks: [],
      metrics: createMetrics(),
    }
    state.messages.push(message)
  }
  return message
}

/**
 * @param {ChatMessage} message
 * @param {string} blockId
 * @param {'text' | 'thinking'} kind
 * @returns {TextLikeBlock}
 */
function ensureTextLikeBlock(message, blockId, kind) {
  let block = message.blocks.find((item) => item.id === blockId)
  if (!block) {
    block = { kind, id: blockId, text: '', startedAt: Date.now(), finishedAt: null }
    message.blocks.push(block)
  }
  return block
}

/**
 * @param {ChatMessage} message
 * @param {string} toolCallId
 * @param {string} [name]
 * @returns {ToolBlock}
 */
function ensureToolBlock(message, toolCallId, name = '') {
  let block = message.blocks.find((item) => item.kind === 'tool' && item.id === toolCallId)
  if (!block) {
    block = {
      kind: 'tool',
      id: toolCallId,
      name,
      input: '',
      startedAt: Date.now(),
      callFinishedAt: null,
      awaiting: false,
      resultText: '',
      resultState: null,
      resultStartedAt: null,
      finishedAt: null,
      metadata: {},
    }
    message.blocks.push(block)
    message.metrics.toolCount += 1
  } else if (name && !block.name) {
    block.name = name
  }
  return block
}

/**
 * @param {unknown} hint
 * @returns {string}
 */
export function normalizeHint(hint) {
  if (typeof hint === 'string') {
    return hint
  }
  if (Array.isArray(hint)) {
    return hint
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
 * @param {string} text
 * @returns {boolean}
 */
function isSystemHint(text) {
  return /^<system-reminder>[\s\S]*<\/system-reminder>\s*$/i.test(text.trim())
}

/**
 * 标记消息已结束，并收尾仍未返回的工具调用。
 * @param {ChatMessage} message
 * @param {string} reason
 */
function finishMessage(message, reason) {
  message.streaming = false
  message.finishedAt = Date.now()
  message.finishedReason = reason
  for (const block of message.blocks) {
    if (block.kind !== 'tool') {
      continue
    }
    block.awaiting = false
    if (!block.resultState && !block.finishedAt) {
      block.resultState = reason === 'interrupted' ? 'interrupted' : block.resultState
      block.finishedAt = message.finishedAt
    }
  }
}

/**
 * 应用单个 SSE 事件。
 * @param {ChatState} state
 * @param {Record<string, any>} event
 * @returns {{ kind: string, type: string }}
 */
export function applyAgentEvent(state, event) {
  const type = event?.type
  if (!type) {
    return { kind: 'ignored', type: '' }
  }

  switch (type) {
    case 'REPLY_START': {
      const message = ensureAssistantMessage(state, event)
      message.streaming = true
      message.startedAt = Date.now()
      message.finishedAt = null
      message.error = null
      state.activeReplyId = message.id
      state.pendingConfirm = null
      state.streamError = null
      return { kind: 'reply-start', type }
    }

    case 'THINKING_BLOCK_START':
    case 'TEXT_BLOCK_START': {
      const message = ensureAssistantMessage(state, event)
      ensureTextLikeBlock(
        message,
        String(event.block_id),
        type === 'TEXT_BLOCK_START' ? 'text' : 'thinking'
      )
      return { kind: 'block', type }
    }

    case 'THINKING_BLOCK_DELTA':
    case 'TEXT_BLOCK_DELTA': {
      const message = ensureAssistantMessage(state, event)
      const block = ensureTextLikeBlock(
        message,
        String(event.block_id),
        type === 'TEXT_BLOCK_DELTA' ? 'text' : 'thinking'
      )
      block.text += event.delta || ''
      return { kind: 'delta', type }
    }

    case 'THINKING_BLOCK_END':
    case 'TEXT_BLOCK_END': {
      const message = ensureAssistantMessage(state, event)
      const block = ensureTextLikeBlock(
        message,
        String(event.block_id),
        type === 'TEXT_BLOCK_END' ? 'text' : 'thinking'
      )
      if (type === 'TEXT_BLOCK_END' && typeof event.text === 'string' && event.text !== '') {
        block.text = event.text
      }
      block.finishedAt = Date.now()
      return { kind: 'block', type }
    }

    case 'HINT_BLOCK': {
      const message = ensureAssistantMessage(state, event)
      const text = normalizeHint(event.hint)
      if (!text) {
        return { kind: 'ignored', type }
      }
      // 运行时的 system-reminder 噪音不进入用户可见的消息流。
      if (isSystemHint(text)) {
        return { kind: 'ignored', type }
      }
      const blockId = String(event.block_id || `hint-${Date.now()}`)
      if (!message.blocks.some((item) => item.id === blockId)) {
        message.blocks.push({ kind: 'hint', id: blockId, text, source: event.source || null })
      }
      return { kind: 'hint', type }
    }

    case 'TOOL_CALL_START': {
      const message = ensureAssistantMessage(state, event)
      const block = ensureToolBlock(message, String(event.tool_call_id), event.tool_call_name || '')
      block.startedAt = Date.now()
      return { kind: 'tool', type }
    }

    case 'TOOL_CALL_DELTA': {
      const message = ensureAssistantMessage(state, event)
      const block = ensureToolBlock(message, String(event.tool_call_id))
      block.input += event.delta || ''
      return { kind: 'tool', type }
    }

    case 'TOOL_CALL_END': {
      const message = ensureAssistantMessage(state, event)
      const block = ensureToolBlock(message, String(event.tool_call_id))
      block.callFinishedAt = Date.now()
      return { kind: 'tool', type }
    }

    case 'TOOL_RESULT_START': {
      const message = ensureAssistantMessage(state, event)
      const block = ensureToolBlock(message, String(event.tool_call_id), event.tool_call_name || '')
      block.resultState = 'running'
      block.resultStartedAt = Date.now()
      return { kind: 'tool', type }
    }

    case 'TOOL_RESULT_TEXT_DELTA': {
      const message = ensureAssistantMessage(state, event)
      const block = ensureToolBlock(message, String(event.tool_call_id))
      block.resultText += event.delta || ''
      return { kind: 'delta', type }
    }

    case 'TOOL_RESULT_END': {
      const message = ensureAssistantMessage(state, event)
      const block = ensureToolBlock(message, String(event.tool_call_id))
      block.resultState = TERMINAL_TOOL_STATES.has(event.state) ? event.state : 'success'
      block.finishedAt = Date.now()
      block.metadata = event.metadata || {}
      return { kind: 'tool', type }
    }

    case 'MODEL_CALL_START': {
      const message = ensureAssistantMessage(state, event)
      message.metrics.modelCalls += 1
      if (event.model_name) {
        message.metrics.modelName = event.model_name
      }
      return { kind: 'metrics', type }
    }

    case 'MODEL_CALL_END': {
      const message = ensureAssistantMessage(state, event)
      message.metrics.inputTokens += Number(event.input_tokens) || 0
      message.metrics.outputTokens += Number(event.output_tokens) || 0
      message.metrics.cacheInputTokens += Number(event.cache_input_tokens) || 0
      return { kind: 'metrics', type }
    }

    case 'REQUIRE_USER_CONFIRM': {
      const message = ensureAssistantMessage(state, event)
      const toolCalls = Array.isArray(event.tool_calls) ? event.tool_calls : []
      for (const toolCall of toolCalls) {
        const id = String(toolCall?.id || '')
        const block = ensureToolBlock(message, id, toolCall?.name || '')
        if (typeof toolCall?.input === 'string' && !block.input) {
          block.input = toolCall.input
        }
        block.awaiting = true
      }
      state.activeReplyId = message.id
      state.pendingConfirm = { replyId: message.id, toolCalls }
      return { kind: 'confirm', type }
    }

    case 'REPLY_END': {
      const message = ensureAssistantMessage(state, event)
      const reason = event.finished_reason || 'completed'
      message.finishedReason = reason
      message.finishedAt = Date.now()
      if (event.error) {
        message.error = event.error.message || event.error.type || String(event.error)
      }
      finishMessage(message, reason)
      state.activeReplyId = null
      state.pendingConfirm = null
      state.lastFinishedReason = reason
      if (message.error) {
        state.streamError = message.error
      }
      return { kind: message.error ? 'error' : 'reply-end', type }
    }

    case 'CUSTOM': {
      const value = event.value
      if (event.name === 'bff_stream_error') {
        state.streamError = value?.message || 'AI service stream interrupted'
        return { kind: 'error', type }
      }
      if (event.name === 'chat_input_failed') {
        state.streamError =
          value?.message || value?.error || 'AI service failed to process the message'
        return { kind: 'error', type }
      }
      return { kind: 'ignored', type }
    }

    default:
      return { kind: 'ignored', type }
  }
}

/**
 * 用户确认后清除等待态；工具结果会通过后续事件补全。
 * @param {ChatState} state
 */
export function resolvePendingConfirm(state) {
  const pending = state.pendingConfirm
  if (pending) {
    const message = findAssistantMessage(state, pending.replyId)
    if (message) {
      for (const block of message.blocks) {
        if (block.kind === 'tool' && block.awaiting) {
          block.awaiting = false
        }
      }
    }
  }
  state.pendingConfirm = null
}
