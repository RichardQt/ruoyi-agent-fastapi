import assert from 'node:assert/strict'
import {
  applyAgentEvent,
  createChatState,
  createUserMessage,
  resolvePendingConfirm,
} from '../../plugins/ai/utils/agent/chatEventReducer.js'

const state = createChatState()
const replyId = 'reply-1'

applyAgentEvent(state, {
  id: 'e1',
  type: 'REPLY_START',
  reply_id: replyId,
  session_id: 'session-1',
  name: 'RuoYi 智能助手',
})
assert.equal(state.messages.length, 1)
assert.equal(state.messages[0].role, 'assistant')
assert.equal(state.messages[0].streaming, true)
assert.equal(state.activeReplyId, replyId)

applyAgentEvent(state, {
  type: 'THINKING_BLOCK_START',
  reply_id: replyId,
  block_id: 'think-1',
})
applyAgentEvent(state, {
  type: 'THINKING_BLOCK_DELTA',
  reply_id: replyId,
  block_id: 'think-1',
  delta: '先分析问题。',
})
applyAgentEvent(state, {
  type: 'THINKING_BLOCK_END',
  reply_id: replyId,
  block_id: 'think-1',
})

applyAgentEvent(state, {
  type: 'HINT_BLOCK',
  reply_id: replyId,
  block_id: 'hint-1',
  hint: '<system-reminder>hidden</system-reminder>',
})
assert.equal(
  state.messages[0].blocks.filter((block) => block.kind === 'hint').length,
  0,
  'runtime system hints stay out of the visible blocks'
)

applyAgentEvent(state, {
  type: 'TEXT_BLOCK_START',
  reply_id: replyId,
  block_id: 'text-1',
})
applyAgentEvent(state, {
  type: 'TEXT_BLOCK_DELTA',
  reply_id: replyId,
  block_id: 'text-1',
  delta: '你好，',
})
applyAgentEvent(state, {
  type: 'TEXT_BLOCK_DELTA',
  reply_id: replyId,
  block_id: 'text-1',
  delta: '世界。',
})
applyAgentEvent(state, {
  type: 'TEXT_BLOCK_END',
  reply_id: replyId,
  block_id: 'text-1',
  text: null,
})
assert.equal(state.messages[0].blocks[1].text, '你好，世界。')
assert.equal(state.messages[0].blocks[1].finishedAt > 0, true)

applyAgentEvent(state, {
  type: 'MODEL_CALL_START',
  reply_id: replyId,
  model_name: 'qwen-plus',
})
applyAgentEvent(state, {
  type: 'MODEL_CALL_END',
  reply_id: replyId,
  input_tokens: 12,
  output_tokens: 34,
  cache_input_tokens: 4,
  finished_reason: 'completed',
})
assert.equal(state.messages[0].metrics.inputTokens, 12)
assert.equal(state.messages[0].metrics.outputTokens, 34)
assert.equal(state.messages[0].metrics.modelName, 'qwen-plus')

const end = applyAgentEvent(state, {
  type: 'REPLY_END',
  reply_id: replyId,
  session_id: 'session-1',
  finished_reason: 'completed',
  error: null,
})
assert.equal(end.kind, 'reply-end')
assert.equal(state.messages[0].streaming, false)
assert.equal(state.activeReplyId, null)

// Tool calls + results aggregate into a single card.
applyAgentEvent(state, {
  type: 'REPLY_START',
  reply_id: 'reply-2',
  name: 'RuoYi 智能助手',
})
applyAgentEvent(state, {
  type: 'TOOL_CALL_START',
  reply_id: 'reply-2',
  tool_call_id: 'call-1',
  tool_call_name: 'get_current_time',
})
applyAgentEvent(state, {
  type: 'TOOL_CALL_DELTA',
  reply_id: 'reply-2',
  tool_call_id: 'call-1',
  delta: '{"tz":"UTC"}',
})
applyAgentEvent(state, {
  type: 'TOOL_CALL_END',
  reply_id: 'reply-2',
  tool_call_id: 'call-1',
})
applyAgentEvent(state, {
  type: 'TOOL_RESULT_START',
  reply_id: 'reply-2',
  tool_call_id: 'call-1',
  tool_call_name: 'get_current_time',
})
applyAgentEvent(state, {
  type: 'TOOL_RESULT_TEXT_DELTA',
  reply_id: 'reply-2',
  tool_call_id: 'call-1',
  delta: '2026-01-01T00:00:00Z',
})
applyAgentEvent(state, {
  type: 'TOOL_RESULT_END',
  reply_id: 'reply-2',
  tool_call_id: 'call-1',
  state: 'success',
})

const toolMessage = state.messages.find((message) => message.id === 'reply-2')
const toolBlock = toolMessage.blocks.find((block) => block.kind === 'tool')
assert.equal(toolBlock.name, 'get_current_time')
assert.equal(toolBlock.input, '{"tz":"UTC"}')
assert.equal(toolBlock.resultText, '2026-01-01T00:00:00Z')
assert.equal(toolBlock.resultState, 'success')
assert.equal(toolMessage.metrics.toolCount, 1)
assert.equal(toolBlock.awaiting, false)

// HITL confirmation keeps the full tool call for the submit payload.
const confirmState = createChatState()
applyAgentEvent(confirmState, {
  type: 'REPLY_START',
  reply_id: 'reply-3',
  name: 'assistant',
})
const require = applyAgentEvent(confirmState, {
  type: 'REQUIRE_USER_CONFIRM',
  reply_id: 'reply-3',
  tool_calls: [
    {
      type: 'tool_call',
      id: 'call-9',
      name: 'Write',
      input: '{"path":"a.txt"}',
      state: 'asking',
    },
  ],
})
assert.equal(require.kind, 'confirm')
assert.equal(confirmState.pendingConfirm.toolCalls.length, 1)
const pendingBlock = confirmState.messages[0].blocks.find((block) => block.kind === 'tool')
assert.equal(pendingBlock.awaiting, true)

resolvePendingConfirm(confirmState)
assert.equal(confirmState.pendingConfirm, null)
assert.equal(pendingBlock.awaiting, false)

// Interrupted replies close unfinished tools rather than leaving them spinning.
const interrupted = createChatState()
applyAgentEvent(interrupted, { type: 'REPLY_START', reply_id: 'reply-4' })
applyAgentEvent(interrupted, {
  type: 'TOOL_CALL_START',
  reply_id: 'reply-4',
  tool_call_id: 'call-4',
  tool_call_name: 'Read',
})
const interruptedEnd = applyAgentEvent(interrupted, {
  type: 'REPLY_END',
  reply_id: 'reply-4',
  finished_reason: 'interrupted',
})
assert.equal(interruptedEnd.kind, 'reply-end')
const interruptedTool = interrupted.messages[0].blocks.find((block) => block.kind === 'tool')
assert.equal(interruptedTool.resultState, 'interrupted')
assert.equal(interrupted.messages[0].finishedReason, 'interrupted')

// Local user messages are shaped consistently for the list renderer.
const userMessage = createUserMessage('你好')
assert.equal(userMessage.role, 'user')
assert.equal(userMessage.blocks[0].text, '你好')
assert.equal(userMessage.streaming, false)
