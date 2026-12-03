export const GRAPH_TOP_K_MIN = 1
export const GRAPH_TOP_K_MAX = 2000
export const GRAPH_TOP_K_DEFAULT = 100
export const GRAPH_TOP_K_PRESETS = [50, 100, 200, 500, 1000]

export const GRAPH_HOPS_MIN = 1
export const GRAPH_HOPS_MAX = 10
export const GRAPH_HOPS_DEFAULT = 1

const CATEGORY_PALETTE = [
  '#2563eb',
  '#0d9488',
  '#d97706',
  '#7c3aed',
  '#e11d48',
  '#0284c7',
  '#059669',
  '#ea580c',
  '#4f46e5',
  '#db2777',
  '#65a30d',
  '#475569',
]

const KGRAPH_STATUS_META = {
  NOT_STARTED: { key: 'notStarted', tone: 'info', isExtracting: false },
  EXTRACTING: { key: 'extracting', tone: 'primary', isExtracting: true },
  SUCCESS: { key: 'success', tone: 'success', isExtracting: false },
  FAILED: { key: 'failed', tone: 'danger', isExtracting: false },
}

export function clampTopK(value, fallback = GRAPH_TOP_K_DEFAULT) {
  const n = Math.round(Number(value))
  if (!Number.isFinite(n)) return fallback
  return Math.min(GRAPH_TOP_K_MAX, Math.max(GRAPH_TOP_K_MIN, n))
}

export function clampHops(value, fallback = GRAPH_HOPS_DEFAULT) {
  const n = Math.round(Number(value))
  if (!Number.isFinite(n)) return fallback
  return Math.min(GRAPH_HOPS_MAX, Math.max(GRAPH_HOPS_MIN, n))
}

export function normalizeKgraphStatus(status) {
  const key = String(status || 'NOT_STARTED')
    .trim()
    .toUpperCase()
  return KGRAPH_STATUS_META[key] || KGRAPH_STATUS_META.NOT_STARTED
}

export function hashCategoryIndex(category) {
  const text = String(category || 'unknown')
    .trim()
    .toLowerCase()
  let hash = 0
  for (let i = 0; i < text.length; i += 1) {
    hash = (hash * 31 + text.charCodeAt(i)) >>> 0
  }
  return hash % CATEGORY_PALETTE.length
}

export function escapeHtml(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

/**
 * 清理上游实体描述中的前缀元信息（如 `type: creative_work; description: ...`），
 * 仅提取 `description:` 后的正文；多段 `description:` 自动去重并按行拼接。
 *
 * @param {string | null | undefined} raw
 */
export function formatEntityDescription(raw) {
  const text = String(raw ?? '').trim()
  if (!text) return ''

  const descMarker = /(?:^|[;\n]\s*)description\s*:\s*/gi
  const matches = Array.from(text.matchAll(descMarker))
  if (matches.length === 0) return text

  const nextFieldPattern = /[;\n]\s*[a-zA-Z_][\w-]*\s*:/g
  const parts = []
  const seen = new Set()

  for (const match of matches) {
    const valueStart = (match.index ?? 0) + match[0].length
    const remainder = text.slice(valueStart)
    nextFieldPattern.lastIndex = 0
    const nextField = nextFieldPattern.exec(remainder)
    const slice = (nextField ? remainder.slice(0, nextField.index) : remainder)
      .trim()
      .replace(/[;；]+$/, '')
      .trim()
    if (slice && !seen.has(slice)) {
      seen.add(slice)
      parts.push(slice)
    }
  }

  return parts.length > 0 ? parts.join('\n') : text
}

/**
 * 规范化后端返回的知识图谱数据，补齐派生字段、过滤悬空边并提取分类统计。
 *
 * @param {Record<string, any> | null | undefined} raw
 */
export function normalizeGraphData(raw) {
  const payload = raw && typeof raw === 'object' ? raw : {}
  const rawNodes = Array.isArray(payload.nodes) ? payload.nodes : []
  const rawLinks = Array.isArray(payload.links) ? payload.links : []

  const nodes = []
  const nodeMap = new Map()

  for (const item of rawNodes) {
    if (!item || typeof item !== 'object') continue
    const id = String(item.id || item.name || '').trim()
    if (!id || nodeMap.has(id)) continue

    const name = String(item.name || id).trim()
    const rawDetail = item.detail && typeof item.detail === 'object' ? item.detail : {}
    const entityType =
      String(rawDetail.entityType || rawDetail.entity_type || item.category || 'unknown').trim() ||
      'unknown'
    const category = String(item.category || entityType).trim() || 'unknown'

    const pagerankNum = Number(rawDetail.pagerank)
    const pagerank = Number.isFinite(pagerankNum) ? pagerankNum : 0

    const rawVal = Number(item.value)
    const value = Number.isFinite(rawVal)
      ? Math.round(rawVal * 100) / 100
      : Math.round(pagerank * 100 * 100) / 100

    const rawSize = Number(item.symbolSize)
    const computedSize = Number.isFinite(rawSize) ? rawSize : 20 + value * 2
    const symbolSize = Math.round(Math.min(60, Math.max(20, computedSize)) * 100) / 100

    const hopVal = rawDetail.hop
    const hop =
      hopVal !== undefined && hopVal !== null && Number.isFinite(Number(hopVal))
        ? Number(hopVal)
        : undefined

    const node = {
      id,
      name,
      category,
      type: String(item.type || 'entity'),
      value,
      symbolSize,
      description: formatEntityDescription(item.description),
      detail: {
        entityType,
        pagerank,
        ...(hop !== undefined ? { hop } : {}),
      },
    }
    nodeMap.set(id, node)
    nodes.push(node)
  }

  const links = []
  const degreeMap = new Map()
  for (const item of rawLinks) {
    if (!item || typeof item !== 'object') continue
    const source = String(item.source || '').trim()
    const target = String(item.target || '').trim()
    if (!source || !target || !nodeMap.has(source) || !nodeMap.has(target)) continue
    links.push({
      source,
      target,
      value: String(item.value || ''),
      description: String(item.description || ''),
    })
    degreeMap.set(source, (degreeMap.get(source) || 0) + 1)
    degreeMap.set(target, (degreeMap.get(target) || 0) + 1)
  }

  const categoryCountMap = new Map()
  for (const node of nodes) {
    node.degree = degreeMap.get(node.id) || 0
    categoryCountMap.set(node.category, (categoryCountMap.get(node.category) || 0) + 1)
  }

  const sortedCategoryNames = Array.from(categoryCountMap.entries())
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .map(([name]) => name)

  const categoryColorMap = new Map()
  const categories = sortedCategoryNames.map((name, idx) => {
    const color =
      idx < CATEGORY_PALETTE.length
        ? CATEGORY_PALETTE[idx]
        : CATEGORY_PALETTE[hashCategoryIndex(name)]
    categoryColorMap.set(name, color)
    return {
      name,
      count: categoryCountMap.get(name) || 0,
      color,
    }
  })

  const rawSummary = payload.summary && typeof payload.summary === 'object' ? payload.summary : {}
  const entityCountRaw = rawSummary.entityCount ?? rawSummary.entity_count
  const relationCountRaw = rawSummary.relationCount ?? rawSummary.relation_count

  return {
    datasetId: String(payload.datasetId || payload.dataset_id || ''),
    documentId: String(payload.documentId || payload.document_id || ''),
    vid: String(payload.vid || ''),
    hops:
      payload.hops !== undefined && payload.hops !== null && Number.isFinite(Number(payload.hops))
        ? Number(payload.hops)
        : undefined,
    nodes,
    links,
    categories,
    categoryColorMap,
    summary: {
      entityCount: Number.isFinite(Number(entityCountRaw)) ? Number(entityCountRaw) : nodes.length,
      relationCount: Number.isFinite(Number(relationCountRaw))
        ? Number(relationCountRaw)
        : links.length,
    },
  }
}

/**
 * 提取指定节点在当前图谱中的所有入边与出边关系。
 *
 * @param {string} nodeId
 * @param {Array<Record<string, any>>} nodes
 * @param {Array<Record<string, any>>} links
 */
export function getNodeRelations(nodeId, nodes = [], links = []) {
  if (!nodeId) return { outgoing: [], incoming: [], total: 0 }
  const nodeMap = new Map(nodes.map((n) => [n.id, n]))
  const outgoing = []
  const incoming = []

  for (const link of links) {
    if (link.source === nodeId) {
      outgoing.push({
        relation: link.value,
        description: link.description,
        peer: nodeMap.get(link.target) || { id: link.target, name: link.target, category: '' },
      })
    } else if (link.target === nodeId) {
      incoming.push({
        relation: link.value,
        description: link.description,
        peer: nodeMap.get(link.source) || { id: link.source, name: link.source, category: '' },
      })
    }
  }

  return {
    outgoing,
    incoming,
    total: outgoing.length + incoming.length,
  }
}

function truncateLabel(text, maxLen = 18) {
  const s = String(text || '')
  return s.length > maxLen ? `${s.slice(0, maxLen - 1)}…` : s
}

/**
 * 构建 ECharts 力导向 / 环形知识图谱配置。
 *
 * @param {ReturnType<typeof normalizeGraphData>} graphData
 * @param {Record<string, any>} options
 */
export function buildEChartsGraphOption(graphData, options = {}) {
  const {
    layout = 'force',
    showEdgeLabels = false,
    hiddenCategories = new Set(),
    searchKeyword = '',
    focusNodeId = '',
    selectedNodeId = '',
    darkMode = false,
    labels = {},
  } = options

  const query = String(searchKeyword || '')
    .trim()
    .toLowerCase()
  const hiddenSet = hiddenCategories instanceof Set ? hiddenCategories : new Set(hiddenCategories)

  const visibleNodes = graphData.nodes.filter(
    (node) => !hiddenSet.has(node.category) || node.id === focusNodeId
  )
  const visibleIds = new Set(visibleNodes.map((n) => n.id))
  const visibleLinks = graphData.links.filter(
    (link) => visibleIds.has(link.source) && visibleIds.has(link.target)
  )

  const categoryIndexMap = new Map(graphData.categories.map((cat, idx) => [cat.name, idx]))

  const textColor = darkMode ? '#e5e7eb' : '#1e293b'
  const mutedColor = darkMode ? '#94a3b8' : '#64748b'
  const surfaceBorder = darkMode ? '#1a1c20' : '#ffffff'
  const edgeBaseColor = darkMode ? 'rgba(148, 163, 184, 0.42)' : 'rgba(100, 116, 139, 0.38)'
  const edgeLabelBg = darkMode ? 'rgba(20, 22, 25, 0.85)' : 'rgba(255, 255, 255, 0.88)'
  const tooltipBg = darkMode ? 'rgba(24, 26, 31, 0.96)' : 'rgba(255, 255, 255, 0.98)'
  const tooltipBorder = darkMode ? 'rgba(255, 255, 255, 0.14)' : 'rgba(15, 23, 42, 0.12)'

  const nodeCount = visibleNodes.length
  const showNodeLabelsByDefault = nodeCount <= 100

  const seriesNodes = visibleNodes.map((node) => {
    const color = graphData.categoryColorMap.get(node.category) || CATEGORY_PALETTE[0]
    const isFocus = Boolean(focusNodeId && node.id === focusNodeId) || node.detail?.hop === 0
    const isSelected = Boolean(selectedNodeId && node.id === selectedNodeId)
    const isMatch =
      !query ||
      node.name.toLowerCase().includes(query) ||
      node.category.toLowerCase().includes(query) ||
      node.description.toLowerCase().includes(query)

    const opacity = query ? (isMatch ? 1 : 0.22) : 1
    const showLabel =
      isFocus ||
      isSelected ||
      (query && isMatch) ||
      showNodeLabelsByDefault ||
      node.symbolSize >= 34

    return {
      id: node.id,
      name: node.name,
      category: categoryIndexMap.get(node.category) ?? 0,
      value: node.value,
      symbolSize: isFocus ? Math.min(64, Math.max(node.symbolSize + 6, 38)) : node.symbolSize,
      rawNode: node,
      itemStyle: {
        color,
        opacity,
        borderColor: isFocus
          ? darkMode
            ? '#f8fafc'
            : '#0f172a'
          : isSelected
            ? '#3b82f6'
            : surfaceBorder,
        borderWidth: isFocus ? 3.5 : isSelected ? 2.8 : 1.5,
        shadowBlur: isFocus ? 18 : isSelected ? 12 : 4,
        shadowColor: isFocus
          ? `${color}88`
          : darkMode
            ? 'rgba(0, 0, 0, 0.45)'
            : 'rgba(15, 23, 42, 0.12)',
      },
      label: {
        show: showLabel,
        position: 'bottom',
        distance: 5,
        formatter: () => truncateLabel(node.name, isFocus ? 24 : 16),
        color: isFocus ? (darkMode ? '#f8fafc' : '#0f172a') : textColor,
        fontSize: isFocus ? 12.5 : 11,
        fontWeight: isFocus || isSelected ? 600 : 500,
        opacity,
      },
    }
  })

  const seriesLinks = visibleLinks.map((link) => {
    const dimLink =
      query &&
      !visibleNodes.some(
        (n) =>
          (n.id === link.source || n.id === link.target) &&
          (n.name.toLowerCase().includes(query) || n.category.toLowerCase().includes(query))
      )
    return {
      source: link.source,
      target: link.target,
      value: link.value,
      rawLink: link,
      lineStyle: {
        color: edgeBaseColor,
        width: 1.3,
        curveness: 0.14,
        opacity: dimLink ? 0.12 : 0.78,
      },
      label: {
        show: Boolean(showEdgeLabels && link.value),
        formatter: () => truncateLabel(link.value, 18),
        fontSize: 10,
        color: mutedColor,
        backgroundColor: edgeLabelBg,
        padding: [1, 4],
        borderRadius: 3,
      },
    }
  })

  const repulsion = nodeCount <= 25 ? 360 : nodeCount <= 80 ? 280 : nodeCount <= 200 ? 210 : 140
  const edgeLength = nodeCount <= 25 ? [90, 170] : nodeCount <= 80 ? [70, 140] : [55, 115]

  return {
    animationDuration: 450,
    animationEasingUpdate: 'cubicOut',
    tooltip: {
      trigger: 'item',
      confine: true,
      backgroundColor: tooltipBg,
      borderColor: tooltipBorder,
      borderWidth: 1,
      padding: [10, 12],
      textStyle: {
        color: textColor,
        fontSize: 12,
      },
      formatter(params) {
        if (params.dataType === 'node') {
          const node = params.data?.rawNode
          if (!node) return escapeHtml(params.name)
          const color = graphData.categoryColorMap.get(node.category) || CATEGORY_PALETTE[0]
          const parts = [
            `<div style="max-width:280px;line-height:1.5;">`,
            `<div style="display:flex;align-items:center;gap:6px;margin-bottom:4px;">`,
            `<span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:${color};flex-shrink:0;"></span>`,
            `<strong style="font-size:13px;word-break:break-word;">${escapeHtml(node.name)}</strong>`,
            `</div>`,
            `<div style="font-size:11.5px;color:${mutedColor};display:flex;flex-wrap:wrap;gap:8px;margin-bottom:4px;">`,
            `<span>${escapeHtml(labels.category || 'Category')}: <strong style="color:${textColor};font-weight:500;">${escapeHtml(node.category)}</strong></span>`,
            `<span>${escapeHtml(labels.pagerank || 'PageRank')}: <strong style="color:${textColor};font-weight:500;">${Number(node.detail?.pagerank || 0).toFixed(4)}</strong></span>`,
          ]
          if (node.detail?.hop !== undefined) {
            parts.push(
              `<span>${escapeHtml(labels.hop || 'Hop')}: <strong style="color:${textColor};font-weight:500;">${node.detail.hop}</strong></span>`
            )
          }
          parts.push(`</div>`)
          if (node.description) {
            const desc =
              node.description.length > 140
                ? `${node.description.slice(0, 140)}…`
                : node.description
            parts.push(
              `<div style="font-size:12px;margin-top:4px;white-space:pre-wrap;word-break:break-word;">${escapeHtml(desc)}</div>`
            )
          }
          if (labels.clickToJump) {
            parts.push(
              `<div style="font-size:11px;color:${mutedColor};margin-top:6px;border-top:1px solid ${tooltipBorder};padding-top:5px;">${escapeHtml(labels.clickToJump)}</div>`
            )
          }
          parts.push(`</div>`)
          return parts.join('')
        }

        if (params.dataType === 'edge') {
          const link = params.data?.rawLink
          if (!link) return ''
          const parts = [
            `<div style="max-width:280px;line-height:1.5;">`,
            `<div style="font-weight:600;margin-bottom:3px;word-break:break-word;">${escapeHtml(link.source)} → ${escapeHtml(link.target)}</div>`,
          ]
          if (link.value) {
            parts.push(
              `<div style="font-size:11.5px;color:${mutedColor};">${escapeHtml(labels.relation || 'Relation')}: <strong style="color:${textColor};font-weight:500;">${escapeHtml(link.value)}</strong></div>`
            )
          }
          if (link.description) {
            parts.push(
              `<div style="font-size:12px;margin-top:4px;white-space:normal;word-break:break-word;">${escapeHtml(link.description)}</div>`
            )
          }
          parts.push(`</div>`)
          return parts.join('')
        }
        return ''
      },
    },
    series: [
      {
        type: 'graph',
        layout: layout === 'circular' ? 'circular' : 'force',
        roam: true,
        draggable: true,
        scaleLimit: { min: 0.15, max: 5 },
        edgeSymbol: ['none', 'arrow'],
        edgeSymbolSize: [4, 7],
        categories: graphData.categories.map((cat) => ({
          name: cat.name,
          itemStyle: { color: cat.color },
        })),
        data: seriesNodes,
        links: seriesLinks,
        circular: {
          rotateLabel: false,
        },
        force: {
          repulsion,
          edgeLength,
          gravity: 0.08,
          friction: 0.6,
          layoutAnimation: nodeCount <= 260,
        },
        emphasis: {
          focus: 'adjacency',
          scale: 1.12,
          lineStyle: {
            width: 2.6,
            opacity: 1,
          },
          label: {
            show: true,
          },
        },
        blur: {
          itemStyle: {
            opacity: 0.18,
          },
          lineStyle: {
            opacity: 0.08,
          },
          label: {
            opacity: 0.2,
          },
        },
      },
    ],
  }
}
