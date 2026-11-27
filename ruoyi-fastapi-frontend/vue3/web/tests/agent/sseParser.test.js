import assert from 'node:assert/strict'
import { createSseParser } from '../../plugins/ai/utils/agent/sseParser.js'

const events = []
const parser = createSseParser((message) => events.push(message))

parser.push('event: custom\ndata: {"type":"TEXT_BLOCK_DELTA",')
parser.push('"delta":"你"}\n\n: heartbeat\n\n')
assert.equal(events.length, 1)
assert.equal(events[0].event, 'custom')
assert.deepEqual(events[0].data, { type: 'TEXT_BLOCK_DELTA', delta: '你' })

parser.push('data: {"type":"REPLY_END",\r\n')
parser.push('data: "finished_reason":"completed"}\r\n\r\n')
assert.equal(events.length, 2)
assert.equal(events[1].data.finished_reason, 'completed')

// Multi-line data is joined with a newline before JSON parsing.
parser.push('data: {"type":"CUSTOM",\ndata: "name":"x"}\n\n')
assert.equal(events.length, 3)
assert.equal(events[2].data.type, 'CUSTOM')

// A lone trailing CR waits for the next chunk instead of dispatching an extra blank line.
parser.push('data: {"type":"HINT_BLOCK"}\r')
assert.equal(events.length, 3)
parser.push('\n\r\n')
assert.equal(events.length, 4)
assert.equal(events[3].data.type, 'HINT_BLOCK')

// Invalid JSON is still surfaced as raw data.
parser.push('data: not-json\n\n')
assert.equal(events.length, 5)
assert.equal(events[4].data, null)
assert.equal(events[4].raw, 'not-json')

// Flush dispatches a final unterminated frame.
parser.push('data: {"type":"REPLY_START"}')
parser.flush()
assert.equal(events.length, 6)
assert.equal(events[5].data.type, 'REPLY_START')

parser.reset()
parser.push('data: {"type":"AFTER_RESET"}\n\n')
assert.equal(events.length, 7)
assert.equal(events[6].data.type, 'AFTER_RESET')
