import { i18n } from '@/i18n'
import { getToken } from '@/utils/auth'
import { getDisplayTimezone } from '@/utils/time'
import { createSseParser } from '../../utils/agent/sseParser'

const MAX_RETRIES = 3
const RETRY_DELAYS = [800, 1600, 3200]

/**
 * 解析非流式错误响应。
 * @param {Response} response
 * @returns {Promise<string>}
 */
async function readErrorMessage(response) {
  try {
    const payload = await response.clone().json()
    if (typeof payload === 'string') {
      return payload
    }
    if (Array.isArray(payload?.detail)) {
      return payload.detail
        .map((item) => item.msg || '')
        .filter(Boolean)
        .join('；')
    }
    return payload?.msg || payload?.detail || response.statusText || 'SSE connection failed'
  } catch {
    try {
      return (await response.text()).slice(0, 300)
    } catch {
      return response.statusText || 'SSE connection failed'
    }
  }
}

/**
 * 建立并维护 AgentScope SSE 连接。
 *
 * 首次连接成功后才 resolve `start()`，因此发送消息前可以先确保订阅已建立。
 * 断线会按退避策略自动重连，重放事件由调用方按事件 id 去重。
 *
 * @param {{
 *   onEvent?: (event: Record<string, any>) => void,
 *   onOpen?: () => void,
 *   onError?: (error: Error, meta: { fatal: boolean }) => void,
 *   onClose?: () => void
 * }} handlers
 */
export function useAgentStream(handlers = {}) {
  let controller = null
  let state = 'closed'
  let key = ''
  let generation = 0
  let retryTimer = null
  let retryWake = null
  let pendingReject = null
  let pendingResolve = null
  let pendingPromise = null

  const identity = (sessionId, agentId) => `${sessionId}:${agentId}`

  const isOpenFor = (sessionId, agentId) => state === 'open' && key === identity(sessionId, agentId)

  const isActiveFor = (sessionId, agentId) =>
    (state === 'open' || state === 'connecting') && key === identity(sessionId, agentId)

  const buildUrl = (sessionId, agentId, after) => {
    const base = import.meta.env.VITE_APP_BASE_API || ''
    const params = new URLSearchParams({ agentId })
    if (after) {
      params.set('after', after)
    }
    return `${base}/ai/agent/session/${encodeURIComponent(sessionId)}/stream?${params.toString()}`
  }

  const settlePending = (error) => {
    if (pendingReject) {
      pendingReject(error)
    }
    pendingReject = null
    pendingResolve = null
    pendingPromise = null
  }

  const cleanupTimer = () => {
    if (retryTimer) {
      clearTimeout(retryTimer)
      retryTimer = null
    }
    if (retryWake) {
      retryWake()
      retryWake = null
    }
  }

  const abort = () => {
    generation += 1
    cleanupTimer()
    state = 'closed'
    key = ''
    if (controller) {
      controller.abort()
      controller = null
    }
    const error = new DOMException('Stream aborted', 'AbortError')
    settlePending(error)
  }

  const fail = (error) => {
    state = 'failed'
    handlers.onError?.(error, { fatal: true })
    handlers.onClose?.()
  }

  const run = async (sessionId, agentId, after, token) => {
    let attempt = 0
    let hasOpened = false
    let lastError = null

    while (token === generation) {
      cleanupTimer()
      try {
        controller = new AbortController()
        const response = await fetch(buildUrl(sessionId, agentId, after), {
          method: 'GET',
          headers: {
            ...i18n.headers,
            Accept: 'text/event-stream',
            Authorization: 'Bearer ' + getToken(),
            'Cache-Control': 'no-cache',
            'X-Timezone': getDisplayTimezone(),
          },
          signal: controller.signal,
        })

        if (token !== generation) {
          return
        }

        if (!response.ok) {
          throw new Error(await readErrorMessage(response))
        }
        const contentType = response.headers.get('content-type') || ''
        if (contentType.includes('application/json')) {
          const payload = await response.json().catch(() => null)
          const message = payload?.msg || payload?.detail || 'SSE connection was rejected'
          throw new Error(String(message))
        }
        if (!response.body) {
          throw new Error('SSE response has no body')
        }

        attempt = 0
        hasOpened = true
        state = 'open'
        if (pendingResolve) {
          pendingResolve()
        }
        pendingResolve = null
        pendingReject = null
        pendingPromise = null
        handlers.onOpen?.()

        const parser = createSseParser(({ data }) => {
          if (data && typeof data === 'object') {
            handlers.onEvent?.(data)
          }
        })
        const reader = response.body.getReader()
        const decoder = new TextDecoder()

        for (;;) {
          const { done, value } = await reader.read()
          if (token !== generation) {
            return
          }
          if (done) {
            break
          }
          parser.push(decoder.decode(value, { stream: true }))
        }
        parser.push(decoder.decode())
        parser.flush()
        state = 'closed'
        handlers.onClose?.()
      } catch (error) {
        if (token !== generation) {
          return
        }
        if (error?.name === 'AbortError') {
          return
        }
        lastError = error instanceof Error ? error : new Error(String(error))
        state = 'closed'
        handlers.onClose?.()
      } finally {
        controller = null
      }

      attempt += 1
      if (attempt > MAX_RETRIES) {
        fail(lastError || new Error('SSE connection lost'))
        return
      }
      if (!hasOpened && pendingReject) {
        // 首次连接尚未建立：让等待中的发送逻辑尽快收到失败。
        settlePending(lastError || new Error('SSE connection failed'))
      }
      handlers.onError?.(lastError || new Error('SSE connection lost'), { fatal: false })
      await new Promise((resolve) => {
        retryWake = resolve
        retryTimer = setTimeout(
          resolve,
          RETRY_DELAYS[Math.min(attempt - 1, RETRY_DELAYS.length - 1)]
        )
      })
      retryWake = null
      retryTimer = null
    }
  }

  /**
   * 启动连接，返回“首次连上”后才 resolve 的 Promise。
   * @param {{ sessionId: string, agentId: string, after?: string }} options
   * @returns {Promise<void>}
   */
  const start = ({ sessionId, agentId, after }) => {
    if (!sessionId || !agentId) {
      return Promise.reject(new Error('sessionId and agentId are required'))
    }
    if (isOpenFor(sessionId, agentId)) {
      return Promise.resolve()
    }
    if (isActiveFor(sessionId, agentId) && pendingPromise) {
      return pendingPromise
    }

    abort()
    const current = generation
    key = identity(sessionId, agentId)
    state = 'connecting'
    pendingPromise = new Promise((resolve, reject) => {
      pendingResolve = resolve
      pendingReject = reject
    })
    run(sessionId, agentId, after, current).catch((error) => {
      if (current === generation) {
        fail(error instanceof Error ? error : new Error(String(error)))
      }
    })
    return pendingPromise
  }

  return {
    start,
    abort,
    isOpenFor,
    isActiveFor,
    get state() {
      return state
    },
    get key() {
      return key
    },
  }
}
