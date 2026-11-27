/**
 * 增量 SSE 解析器。
 *
 * 兼容 `\n`、`\r\n` 与单独的 `\r`，支持多行 data、注释心跳和可选 event 名。
 * 解析失败的行不会中断流，交由回调按原始文本自行处理。
 *
 * @param {(message: { event: string, data: unknown, raw: string }) => void} onMessage
 * @returns {{ push: (text: string) => void, flush: () => void, reset: () => void }}
 */
export function createSseParser(onMessage) {
  let buffer = ''
  let eventName = ''
  let dataLines = []

  const dispatch = () => {
    if (dataLines.length === 0) {
      eventName = ''
      return
    }
    const raw = dataLines.join('\n')
    const event = eventName
    dataLines = []
    eventName = ''
    if (!raw) {
      return
    }
    let data = null
    try {
      data = JSON.parse(raw)
    } catch {
      data = null
    }
    onMessage({ event, data, raw })
  }

  const handleLine = (line) => {
    if (line === '') {
      dispatch()
      return
    }
    if (line.startsWith(':')) {
      return
    }
    const colon = line.indexOf(':')
    const field = colon === -1 ? line : line.slice(0, colon)
    let value = colon === -1 ? '' : line.slice(colon + 1)
    if (value.startsWith(' ')) {
      value = value.slice(1)
    }
    if (field === 'event') {
      eventName = value
    } else if (field === 'data') {
      dataLines.push(value)
    }
  }

  const push = (text) => {
    if (!text) {
      return
    }
    buffer += text
    for (;;) {
      const match = /\r\n|\n|\r/.exec(buffer)
      if (!match) {
        break
      }
      // 块末尾的 \r 可能只是 \r\n 的前半段，等下一块再判断。
      if (match[0] === '\r' && match.index === buffer.length - 1) {
        break
      }
      const line = buffer.slice(0, match.index)
      buffer = buffer.slice(match.index + match[0].length)
      handleLine(line)
    }
  }

  const flush = () => {
    if (buffer) {
      const line = buffer.endsWith('\r') ? buffer.slice(0, -1) : buffer
      buffer = ''
      if (line) {
        handleLine(line)
      }
    }
    dispatch()
  }

  const reset = () => {
    buffer = ''
    eventName = ''
    dataLines = []
  }

  return { push, flush, reset }
}
