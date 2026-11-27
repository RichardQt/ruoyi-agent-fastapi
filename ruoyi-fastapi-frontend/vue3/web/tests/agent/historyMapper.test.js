import assert from 'node:assert/strict'
import { mapHistoryMessages } from '../../plugins/ai/utils/agent/historyMapper.js'

const history = [
  {
    id: 'user-1',
    role: 'user',
    created_at: '2026-01-01T00:00:00+00:00',
    content: [
      {
        type: 'text',
        id: 'user-text-1',
        text: '帮我查一下时间',
      },
    ],
    usage: null,
  },
  {
    id: 'reply-1',
    role: 'assistant',
    name: 'RuoYi 智能助手',
    created_at: '2026-01-01T00:00:01+00:00',
    finished_at: '2026-01-01T00:00:05+00:00',
    finished_reason: 'completed',
    usage: { input_tokens: 10, output_tokens: 20, cache_input_tokens: 3 },
    content: [
      {
        type: 'hint',
        id: 'hint-1',
        hint: '<system-reminder>runtime</system-reminder>',
      },
      {
        type: 'thinking',
        id: 'think-1',
        thinking: '需要调用时间工具。',
        created_at: '2026-01-01T00:00:01+00:00',
        finished_at: '2026-01-01T00:00:02+00:00',
      },
      {
        type: 'tool_call',
        id: 'call-1',
        name: 'get_current_time',
        input: '{}',
        state: 'finished',
        created_at: '2026-01-01T00:00:02+00:00',
        finished_at: '2026-01-01T00:00:03+00:00',
      },
      {
        type: 'tool_result',
        id: 'call-1',
        name: 'get_current_time',
        state: 'success',
        output: [
          {
            type: 'text',
            text: '2026-01-01T00:00:03Z',
          },
        ],
        created_at: '2026-01-01T00:00:03+00:00',
        finished_at: '2026-01-01T00:00:04+00:00',
      },
      {
        type: 'text',
        id: 'text-1',
        text: '现在是 **00:00**。',
        created_at: '2026-01-01T00:00:04+00:00',
        finished_at: '2026-01-01T00:00:05+00:00',
      },
    ],
  },
  {
    id: 'system-1',
    role: 'system',
    content: [{ type: 'text', text: 'ignored' }],
  },
]

const messages = mapHistoryMessages(history)
assert.equal(messages.length, 2)
assert.equal(messages[0].role, 'user')
assert.equal(messages[0].blocks[0].text, '帮我查一下时间')

const reply = messages[1]
assert.equal(reply.id, 'reply-1')
assert.equal(reply.name, 'RuoYi 智能助手')
assert.equal(reply.streaming, false)
assert.equal(reply.metrics.inputTokens, 10)
assert.equal(reply.metrics.outputTokens, 20)
assert.equal(reply.metrics.cacheInputTokens, 3)

const blocks = reply.blocks
assert.equal(blocks.filter((block) => block.kind === 'hint').length, 0)
assert.equal(blocks[0].kind, 'thinking')
assert.equal(blocks[0].text, '需要调用时间工具。')
const tool = blocks.find((block) => block.kind === 'tool')
assert.equal(tool.name, 'get_current_time')
assert.equal(tool.input, '{}')
assert.equal(tool.resultText, '2026-01-01T00:00:03Z')
assert.equal(tool.resultState, 'success')
assert.equal(blocks.filter((block) => block.kind === 'tool').length, 1, 'call and result merge')
assert.equal(blocks[blocks.length - 1].kind, 'text')
assert.match(blocks[blocks.length - 1].text, /00:00/)

// Empty or malformed inputs do not throw.
assert.deepEqual(mapHistoryMessages([]), [])
assert.deepEqual(mapHistoryMessages(null), [])
