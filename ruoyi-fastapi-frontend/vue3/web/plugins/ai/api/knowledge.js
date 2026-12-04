import { i18n } from '@/i18n'
import { getToken } from '@/utils/auth'
import { getDisplayTimezone } from '@/utils/time'
import request from '@/utils/request'
import { createSseParser } from '../utils/agent/sseParser'

/**
 * 知识库管理 BFF 接口封装。
 * 所有请求统一通过 RuoYi 后端 /ai/knowledge/* 代理，上游前缀由根目录 .env 控制，
 * 并在服务端严格校验普通用户/管理员的可见范围与管理权限。
 */

export function getKnowledgeHealth() {
  return request({
    url: '/ai/knowledge/health',
    method: 'get',
    timeout: 15000,
  })
}

export function listEmbeddingModels() {
  return request({
    url: '/ai/knowledge/embedding-models',
    method: 'get',
    timeout: 15000,
  })
}

export function listDatasets(params) {
  return request({
    url: '/ai/knowledge/datasets',
    method: 'get',
    params,
    timeout: 30000,
  })
}

export function getDataset(datasetId) {
  return request({
    url: '/ai/knowledge/datasets/' + encodeURIComponent(datasetId),
    method: 'get',
    timeout: 20000,
  })
}

export function createDataset(data) {
  return request({
    url: '/ai/knowledge/datasets',
    method: 'post',
    data,
    timeout: 30000,
  })
}

export function updateDataset(datasetId, data) {
  return request({
    url: '/ai/knowledge/datasets/' + encodeURIComponent(datasetId),
    method: 'put',
    data,
    timeout: 30000,
  })
}

export function deleteDatasets(ids) {
  return request({
    url: '/ai/knowledge/datasets',
    method: 'delete',
    data: { ids },
    timeout: 30000,
  })
}

export function syncDatasets() {
  return request({
    url: '/ai/knowledge/datasets/sync',
    method: 'post',
    timeout: 60000,
    headers: {
      repeatSubmit: false,
    },
  })
}

export function listDocuments(datasetId, params) {
  return request({
    url: '/ai/knowledge/datasets/' + encodeURIComponent(datasetId) + '/documents',
    method: 'get',
    params,
    timeout: 30000,
  })
}

export function getDocument(datasetId, documentId) {
  return request({
    url:
      '/ai/knowledge/datasets/' +
      encodeURIComponent(datasetId) +
      '/documents/' +
      encodeURIComponent(documentId),
    method: 'get',
    timeout: 20000,
  })
}

export function updateDocumentChunkMethod(datasetId, documentId, data) {
  return request({
    url:
      '/ai/knowledge/datasets/' +
      encodeURIComponent(datasetId) +
      '/documents/' +
      encodeURIComponent(documentId),
    method: 'put',
    data,
    timeout: 30000,
    skipErrorMessage: true,
    headers: {
      repeatSubmit: false,
    },
  })
}

export function uploadDocument(datasetId, file, onProgress) {
  const formData = new FormData()
  formData.append('file', file)
  return request({
    url: '/ai/knowledge/datasets/' + encodeURIComponent(datasetId) + '/documents/upload',
    method: 'post',
    data: formData,
    timeout: 120000,
    headers: {
      'Content-Type': 'multipart/form-data',
      encrypt: false,
      repeatSubmit: false,
    },
    onUploadProgress: (event) => {
      if (onProgress && event.total) {
        onProgress(Math.min(99, Math.round((event.loaded * 100) / event.total)))
      }
    },
  })
}

export function deleteDocuments(datasetId, ids) {
  return request({
    url: '/ai/knowledge/datasets/' + encodeURIComponent(datasetId) + '/documents',
    method: 'delete',
    data: { ids },
    timeout: 30000,
  })
}

export function startParseDocuments(datasetId, documentIds, options = {}) {
  const { extractKg = true, kgMode = 'discovery' } = options
  return request({
    url: '/ai/knowledge/datasets/' + encodeURIComponent(datasetId) + '/parse',
    method: 'post',
    data: {
      documentIds,
      extractKg,
      kgMode,
    },
    timeout: 30000,
    headers: {
      repeatSubmit: false,
    },
  })
}

export function stopParseDocuments(datasetId, documentIds) {
  return request({
    url: '/ai/knowledge/datasets/' + encodeURIComponent(datasetId) + '/parse',
    method: 'delete',
    data: { documentIds },
    timeout: 30000,
  })
}

export function listDocumentChunks(datasetId, documentId, params) {
  return request({
    url:
      '/ai/knowledge/datasets/' +
      encodeURIComponent(datasetId) +
      '/documents/' +
      encodeURIComponent(documentId) +
      '/chunks',
    method: 'get',
    params,
    timeout: 30000,
  })
}

export function retrieveKnowledge(data) {
  return request({
    url: '/ai/knowledge/retrieval',
    method: 'post',
    data,
    timeout: 45000,
    headers: {
      repeatSubmit: false,
    },
  })
}

// ----------------------------------------------------------------------
// Knowledge Graph (Extraction Status, Parent Graph, Subgraph, Neighbors)
// ----------------------------------------------------------------------

export function getDocumentKgraphStatus(datasetId, documentId) {
  return request({
    url:
      '/ai/knowledge/datasets/' +
      encodeURIComponent(datasetId) +
      '/documents/' +
      encodeURIComponent(documentId) +
      '/kgraph/status',
    method: 'get',
    timeout: 20000,
  })
}

export function getKnowledgeGraph(datasetId, params = {}) {
  return request({
    url: '/ai/knowledge/datasets/' + encodeURIComponent(datasetId) + '/kgraph/graph',
    method: 'get',
    params,
    timeout: 45000,
  })
}

export function getDocumentSubgraph(datasetId, documentId, params = {}) {
  return request({
    url:
      '/ai/knowledge/datasets/' +
      encodeURIComponent(datasetId) +
      '/kgraph/documents/' +
      encodeURIComponent(documentId) +
      '/subgraph',
    method: 'get',
    params,
    timeout: 45000,
  })
}

export function getKnowledgeGraphNeighbors(datasetId, params = {}) {
  return request({
    url: '/ai/knowledge/datasets/' + encodeURIComponent(datasetId) + '/kgraph/neighbors',
    method: 'get',
    params,
    timeout: 45000,
  })
}

// ----------------------------------------------------------------------
// Knowledge Base Chat (Multi-KB RAG Streaming + Citations)
// ----------------------------------------------------------------------

export function getKnowledgeChatOptions() {
  return request({
    url: '/ai/knowledge/chat/options',
    method: 'get',
    timeout: 25000,
  })
}

async function readStreamErrorMessage(response) {
  try {
    const payload = await response.clone().json()
    if (typeof payload === 'string' && payload.trim()) return payload.trim()
    if (typeof payload?.msg === 'string' && payload.msg.trim()) return payload.msg.trim()
    if (typeof payload?.detail === 'string' && payload.detail.trim()) return payload.detail.trim()
    if (payload?.detail && typeof payload.detail.message === 'string')
      return payload.detail.message.trim()
    if (Array.isArray(payload?.detail)) {
      const joined = payload.detail
        .map((item) => item?.msg || '')
        .filter(Boolean)
        .join('；')
      if (joined) return joined
    }
  } catch {
    // fallback to plain text
  }
  try {
    const text = (await response.text()).trim()
    if (text) return text.slice(0, 300)
  } catch {
    // ignore
  }
  return response.statusText || `HTTP ${response.status}`
}

/**
 * 发起多知识库流式问答（POST + SSE），使用 fetch 读取流避免 axios 缓冲或加密干扰。
 *
 * @param {Record<string, any>} payload
 * @param {{
 *   onStage?: (data: any) => void,
 *   onCitations?: (data: any) => void,
 *   onThinking?: (delta: string) => void,
 *   onDelta?: (delta: string) => void,
 *   onDone?: (data: any) => void,
 *   onError?: (message: string) => void,
 * }} handlers
 * @param {AbortSignal} [signal]
 */
export async function streamKnowledgeChat(payload, handlers = {}, signal) {
  const base = import.meta.env.VITE_APP_BASE_API || ''
  const headers = {
    'Content-Type': 'application/json',
    Accept: 'text/event-stream',
    ...i18n.headers,
    'X-Timezone': getDisplayTimezone(),
  }
  const token = getToken()
  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  const response = await fetch(`${base}/ai/knowledge/chat/stream`, {
    method: 'POST',
    headers,
    body: JSON.stringify(payload),
    signal,
  })

  if (!response.ok) {
    const message = await readStreamErrorMessage(response)
    throw new Error(message)
  }
  if (!response.body) {
    throw new Error('SSE stream body is empty')
  }

  let terminalReceived = false
  const parser = createSseParser(({ event, data }) => {
    if (!data || typeof data !== 'object') return
    if (event === 'stage') {
      handlers.onStage?.(data)
    } else if (event === 'citations') {
      handlers.onCitations?.(data)
    } else if (event === 'thinking') {
      if (data.delta) handlers.onThinking?.(String(data.delta))
    } else if (event === 'delta') {
      if (data.delta) handlers.onDelta?.(String(data.delta))
    } else if (event === 'done') {
      terminalReceived = true
      handlers.onDone?.(data)
    } else if (event === 'error') {
      terminalReceived = true
      handlers.onError?.(String(data.message || 'Generation failed'))
    }
  })

  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8')
  try {
    for (;;) {
      const { value, done } = await reader.read()
      if (done) break
      if (value) {
        parser.push(decoder.decode(value, { stream: true }))
      }
    }
    parser.push(decoder.decode())
    parser.flush()
    if (!terminalReceived) {
      handlers.onDone?.({})
    }
  } finally {
    reader.releaseLock()
  }
}
