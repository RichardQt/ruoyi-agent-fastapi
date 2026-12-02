import assert from 'node:assert/strict'
import {
  buildEChartsGraphOption,
  clampHops,
  clampTopK,
  formatEntityDescription,
  getNodeRelations,
  normalizeGraphData,
  normalizeKgraphStatus,
} from '../../plugins/ai/utils/knowledge/graph.js'

// Separate bounds for topK (1-2000) vs hops (1-10)
assert.equal(clampTopK(0), 1)
assert.equal(clampTopK(2500), 2000)
assert.equal(clampTopK(200), 200)
assert.equal(clampTopK('bad'), 200)

assert.equal(clampHops(0), 1)
assert.equal(clampHops(15), 10)
assert.equal(clampHops(3), 3)
assert.equal(clampHops(undefined), 1)

// Extraction status mapping
assert.equal(normalizeKgraphStatus('EXTRACTING').isExtracting, true)
assert.equal(normalizeKgraphStatus('SUCCESS').tone, 'success')
assert.equal(normalizeKgraphStatus('FAILED').tone, 'danger')
assert.equal(normalizeKgraphStatus('NOT_STARTED').key, 'notStarted')

// Entity description cleanup
assert.equal(
  formatEntityDescription(
    'type: creative_work; description: Qwen3-8B / 27B/32B等，语音识别为“千万/千文”，并发控制技术方案'
  ),
  'Qwen3-8B / 27B/32B等，语音识别为“千万/千文”，并发控制技术方案'
)
assert.equal(
  formatEntityDescription(
    'type: organization; description: 生产级系统; type: creative_work; description: 统一对话入口'
  ),
  '生产级系统\n统一对话入口'
)
assert.equal(
  formatEntityDescription(
    'description: builds sites like x.ai: plain copy (none; a render only when asked).; disable-model-invocation: true'
  ),
  'builds sites like x.ai: plain copy (none; a render only when asked).'
)
assert.equal(
  formatEntityDescription('任务内容: 部署验证; 关键要求: 平滑过渡'),
  '任务内容: 部署验证; 关键要求: 平滑过渡'
)

// Graph normalization, derived fields, and dangling link filtering
const graph = normalizeGraphData({
  datasetId: 'ds-1',
  nodes: [
    {
      id: 'StarTech',
      name: 'StarTech',
      category: 'organization',
      type: 'entity',
      value: 12.5,
      symbolSize: 45,
      description: 'Tech company',
      detail: { entityType: 'organization', pagerank: 0.125, hop: 0 },
    },
    {
      id: 'Alice',
      name: 'Alice',
      category: 'person',
      detail: { entity_type: 'person', pagerank: 0.4, hop: 1 },
    },
  ],
  links: [
    { source: 'Alice', target: 'StarTech', value: 'founded_by', description: 'founder' },
    { source: 'MissingNode', target: 'StarTech', value: 'ghost_edge', description: '' },
  ],
  summary: { entityCount: 2, relationCount: 1 },
})

assert.equal(graph.nodes.length, 2)
assert.equal(graph.links.length, 1)
assert.equal(graph.nodes[1].value, 40)
assert.equal(graph.nodes[1].symbolSize, 60)
assert.equal(graph.nodes[0].detail.hop, 0)
assert.equal(graph.nodes[1].detail.hop, 1)
assert.equal(graph.categories.length, 2)

// Node relations helper
const rels = getNodeRelations('StarTech', graph.nodes, graph.links)
assert.equal(rels.outgoing.length, 0)
assert.equal(rels.incoming.length, 1)
assert.equal(rels.incoming[0].peer.id, 'Alice')
assert.equal(rels.incoming[0].relation, 'founded_by')

// ECharts option construction with category filtering & dark mode
const option = buildEChartsGraphOption(graph, {
  layout: 'force',
  showEdgeLabels: true,
  hiddenCategories: new Set(['person']),
  focusNodeId: 'StarTech',
  darkMode: true,
})
assert.equal(option.series[0].type, 'graph')
assert.equal(option.series[0].data.length, 1)
assert.equal(option.series[0].data[0].id, 'StarTech')
assert.equal(option.series[0].links.length, 0)
