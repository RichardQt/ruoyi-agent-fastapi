<template>
  <div class="kg-explorer">
    <!-- Top Control Bar -->
    <div class="kg-toolbar">
      <div class="kg-toolbar__nav">
        <span
          class="kg-mode-pill"
          :class="isNeighborView ? 'is-neighbor' : 'is-root'"
        >
          <el-icon :size="12">
            <Share v-if="!isNeighborView" />
            <Connection v-else />
          </el-icon>
          <span>
            {{
              isNeighborView
                ? t('plugin.ai:knowledgeGraph.neighborBadge', { hops })
                : mode === 'subgraph'
                  ? t('plugin.ai:knowledgeGraph.subgraphBadge')
                  : t('plugin.ai:knowledgeGraph.parentGraphBadge')
            }}
          </span>
        </span>

        <template v-if="isNeighborView">
          <el-button
            size="small"
            text
            @click="goBack"
          >
            <el-icon><ArrowLeft /></el-icon>
            <span>{{ t('plugin.ai:knowledgeGraph.backStep') }}</span>
          </el-button>

          <el-button
            size="small"
            plain
            @click="resetToRoot"
          >
            <span>
              {{
                mode === 'subgraph'
                  ? t('plugin.ai:knowledgeGraph.returnRootSubgraph')
                  : t('plugin.ai:knowledgeGraph.returnRootParent')
              }}
            </span>
          </el-button>
        </template>

        <nav
          v-if="navStack.length > 1"
          class="kg-breadcrumbs"
          :aria-label="t('plugin.ai:knowledgeGraph.title')"
        >
          <template
            v-for="(step, idx) in visibleTrail"
            :key="step.key"
          >
            <span
              v-if="idx > 0"
              class="kg-breadcrumbs__sep"
            >
              /
            </span>
            <button
              type="button"
              class="kg-breadcrumbs__item"
              :class="{ 'is-current': step.stackIndex === navStack.length - 1 }"
              :title="step.label"
              @click="jumpToHistory(step.stackIndex)"
            >
              {{ step.label }}
            </button>
          </template>
        </nav>
      </div>

      <div class="kg-toolbar__controls">
        <el-input
          v-model="searchKeyword"
          :placeholder="t('plugin.ai:knowledgeGraph.searchNodePlaceholder')"
          clearable
          size="small"
          class="kg-search-input"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <el-tooltip
          :content="t('plugin.ai:knowledgeGraph.hopsTooltip')"
          placement="bottom"
        >
          <div class="kg-control-group">
            <span class="kg-control-label">{{ t('plugin.ai:knowledgeGraph.hopsLabel') }}</span>
            <el-input-number
              :model-value="hops"
              :min="GRAPH_HOPS_MIN"
              :max="GRAPH_HOPS_MAX"
              :step="1"
              size="small"
              controls-position="right"
              class="kg-hops-input"
              @change="handleHopsChange"
              @keydown.enter="blurOnEnter"
            />
          </div>
        </el-tooltip>

        <el-tooltip
          v-if="!isNeighborView"
          :content="t('plugin.ai:knowledgeGraph.topKTooltip')"
          placement="bottom"
        >
          <div class="kg-control-group">
            <span class="kg-control-label">{{ t('plugin.ai:knowledgeGraph.topKLabel') }}</span>
            <el-input-number
              :model-value="topK"
              :min="GRAPH_TOP_K_MIN"
              :max="GRAPH_TOP_K_MAX"
              :step="50"
              size="small"
              controls-position="right"
              class="kg-topk-input"
              @change="handleTopKChange"
              @keydown.enter="blurOnEnter"
            />
          </div>
        </el-tooltip>

        <div class="kg-layout-switch">
          <button
            type="button"
            class="kg-seg-btn"
            :class="{ 'is-active': layout === 'force' }"
            @click="layout = 'force'"
          >
            {{ t('plugin.ai:knowledgeGraph.layoutForce') }}
          </button>
          <button
            type="button"
            class="kg-seg-btn"
            :class="{ 'is-active': layout === 'circular' }"
            @click="layout = 'circular'"
          >
            {{ t('plugin.ai:knowledgeGraph.layoutCircular') }}
          </button>
        </div>

        <el-checkbox
          v-model="showEdgeLabels"
          size="small"
          class="kg-edge-toggle"
        >
          {{ t('plugin.ai:knowledgeGraph.showEdgeLabels') }}
        </el-checkbox>

        <el-button
          size="small"
          text
          :loading="loading"
          @click="refresh"
        >
          <el-icon><Refresh /></el-icon>
        </el-button>

        <el-button
          size="small"
          :type="inspectorOpen ? 'primary' : undefined"
          plain
          @click="inspectorOpen = !inspectorOpen"
        >
          <el-icon><InfoFilled /></el-icon>
          <span class="kg-hide-sm">{{ t('plugin.ai:knowledgeGraph.toggleInspector') }}</span>
        </el-button>
      </div>
    </div>

    <!-- Optional Banner Slot (e.g. Document extraction status) -->
    <slot name="banner" />

    <!-- Summary + Category Filter Strip -->
    <div
      v-if="graphData.nodes.length > 0 || errorMessage"
      class="kg-meta-bar"
    >
      <div class="kg-summary-pills kb-tabular">
        <span class="kg-stat-chip">
          {{ t('plugin.ai:knowledgeGraph.entityCount', { count: graphData.summary.entityCount }) }}
        </span>
        <span class="kg-stat-chip">
          {{
            t('plugin.ai:knowledgeGraph.relationCount', { count: graphData.summary.relationCount })
          }}
        </span>
      </div>

      <div
        v-if="graphData.categories.length > 0"
        class="kg-category-strip"
      >
        <button
          v-for="cat in graphData.categories"
          :key="cat.name"
          type="button"
          class="kg-cat-chip"
          :class="{ 'is-hidden': hiddenCategories.has(cat.name) }"
          @click="toggleCategory(cat.name)"
        >
          <span
            class="kg-cat-chip__dot"
            :style="{ backgroundColor: cat.color }"
          />
          <span class="kg-cat-chip__name">{{ cat.name }}</span>
          <span class="kg-cat-chip__count kb-tabular">{{ cat.count }}</span>
        </button>

        <button
          v-if="hiddenCategories.size > 0"
          type="button"
          class="kg-cat-reset"
          @click="resetCategories"
        >
          {{ t('plugin.ai:knowledgeGraph.resetCategories') }}
        </button>
      </div>
    </div>

    <!-- Error Banner -->
    <div
      v-if="errorMessage"
      class="kg-error-strip"
      role="alert"
    >
      <div class="kg-error-strip__left">
        <el-icon><WarningFilled /></el-icon>
        <span>{{ errorMessage }}</span>
      </div>
      <el-button
        size="small"
        text
        @click="refresh"
      >
        {{ t('plugin.ai:knowledgeBase.retry') }}
      </el-button>
    </div>

    <!-- Workspace: Canvas + Inspector -->
    <div class="kg-stage">
      <div class="kg-canvas-wrap">
        <div
          ref="canvasRef"
          class="kg-canvas"
        />

        <!-- Floating Canvas Controls -->
        <div
          v-if="visibleNodeCount > 0"
          class="kg-canvas-hud"
        >
          <div class="kg-zoom-bar">
            <el-tooltip
              :content="t('plugin.ai:knowledgeGraph.zoomIn')"
              placement="top"
            >
              <button
                type="button"
                class="kg-hud-btn"
                :aria-label="t('plugin.ai:knowledgeGraph.zoomIn')"
                @click="zoomBy(1.25)"
              >
                <el-icon><ZoomIn /></el-icon>
              </button>
            </el-tooltip>
            <el-tooltip
              :content="t('plugin.ai:knowledgeGraph.zoomOut')"
              placement="top"
            >
              <button
                type="button"
                class="kg-hud-btn"
                :aria-label="t('plugin.ai:knowledgeGraph.zoomOut')"
                @click="zoomBy(0.8)"
              >
                <el-icon><ZoomOut /></el-icon>
              </button>
            </el-tooltip>
            <el-tooltip
              :content="t('plugin.ai:knowledgeGraph.fitView')"
              placement="top"
            >
              <button
                type="button"
                class="kg-hud-btn"
                :aria-label="t('plugin.ai:knowledgeGraph.fitView')"
                @click="resetView"
              >
                <el-icon><Aim /></el-icon>
              </button>
            </el-tooltip>
          </div>

          <span class="kg-jump-tip">
            {{ t('plugin.ai:knowledgeGraph.jumpHint', { hops }) }}
          </span>
        </div>

        <!-- Empty State Overlay -->
        <div
          v-if="!loading && visibleNodeCount === 0"
          class="kg-empty-overlay"
        >
          <div class="kg-empty-card">
            <el-icon
              class="kg-empty-card__icon"
              :size="34"
            >
              <Share />
            </el-icon>
            <h3 class="kg-empty-card__title">{{ emptyStateContent.title }}</h3>
            <p class="kg-empty-card__desc">{{ emptyStateContent.desc }}</p>
            <div class="kg-empty-card__actions">
              <el-button
                v-if="graphData.nodes.length > 0 && (hiddenCategories.size > 0 || searchKeyword)"
                size="small"
                @click="clearLocalFilters"
              >
                {{ t('plugin.ai:knowledgeGraph.resetCategories') }}
              </el-button>
              <el-button
                v-else-if="isNeighborView"
                size="small"
                type="primary"
                plain
                @click="resetToRoot"
              >
                {{
                  mode === 'subgraph'
                    ? t('plugin.ai:knowledgeGraph.returnRootSubgraph')
                    : t('plugin.ai:knowledgeGraph.returnRootParent')
                }}
              </el-button>
            </div>
          </div>
        </div>

        <!-- Loading Overlay -->
        <div
          v-if="loading"
          class="kg-loading-overlay"
          aria-live="polite"
        >
          <el-icon
            class="is-loading"
            :size="22"
          >
            <Loading />
          </el-icon>
        </div>
      </div>

      <!-- Collapsible Right Node Inspector -->
      <aside
        v-if="inspectorOpen"
        class="kg-inspector"
      >
        <div class="kg-inspector__head">
          <h3 class="kg-inspector__title">
            {{
              selectedNode
                ? t('plugin.ai:knowledgeGraph.inspectorTitle')
                : t('plugin.ai:knowledgeGraph.inspectorTopEntities')
            }}
          </h3>
          <el-button
            size="small"
            text
            circle
            @click="inspectorOpen = false"
          >
            <el-icon><Close /></el-icon>
          </el-button>
        </div>

        <div class="kg-inspector__body">
          <!-- Selected Node Detail -->
          <template v-if="selectedNode">
            <div class="kg-node-hero">
              <div class="kg-node-hero__head">
                <span
                  class="kg-node-dot"
                  :style="{ backgroundColor: getNodeColor(selectedNode.category) }"
                />
                <span
                  class="kg-node-hero__name"
                  :title="selectedNode.name"
                >
                  {{ selectedNode.name }}
                </span>
                <el-button
                  link
                  size="small"
                  :title="t('plugin.ai:copy')"
                  @click="copyNodeId(selectedNode.id)"
                >
                  <el-icon><CopyDocument /></el-icon>
                </el-button>
              </div>

              <div class="kg-node-hero__badges">
                <span class="kg-pill">{{ selectedNode.category }}</span>
                <span
                  v-if="selectedNode.detail?.hop !== undefined"
                  class="kg-pill is-accent kb-tabular"
                >
                  {{ t('plugin.ai:knowledgeGraph.fieldHopLevel') }}: {{ selectedNode.detail.hop }}
                </span>
              </div>

              <el-button
                v-if="!isNeighborView || activeFocusVid !== selectedNode.id"
                type="primary"
                size="small"
                plain
                class="kg-node-hero__jump"
                @click="jumpToNode(selectedNode)"
              >
                <el-icon><Connection /></el-icon>
                <span>{{ t('plugin.ai:knowledgeGraph.jumpToNode', { hops }) }}</span>
              </el-button>
            </div>

            <div class="kg-metrics-grid kb-tabular">
              <div class="kg-metric-box">
                <span class="kg-metric-box__label">{{
                  t('plugin.ai:knowledgeGraph.fieldPagerank')
                }}</span>
                <span class="kg-metric-box__value">{{
                  Number(selectedNode.detail?.pagerank || 0).toFixed(4)
                }}</span>
              </div>
              <div class="kg-metric-box">
                <span class="kg-metric-box__label">{{
                  t('plugin.ai:knowledgeGraph.fieldWeight')
                }}</span>
                <span class="kg-metric-box__value">{{ selectedNode.value }}</span>
              </div>
            </div>

            <div class="kg-inspector-section">
              <span class="kg-inspector-section__label">{{
                t('plugin.ai:knowledgeGraph.fieldDescription')
              }}</span>
              <p class="kg-node-desc">
                {{ selectedNode.description || t('plugin.ai:knowledgeGraph.noDescription') }}
              </p>
            </div>

            <div class="kg-inspector-section">
              <span class="kg-inspector-section__label">
                {{
                  t('plugin.ai:knowledgeGraph.relationsTitle', { count: selectedRelations.total })
                }}
              </span>

              <div
                v-if="selectedRelations.total === 0"
                class="kg-rel-empty"
              >
                {{ t('plugin.ai:knowledgeGraph.noRelations') }}
              </div>

              <div
                v-else
                class="kg-rel-groups"
              >
                <div
                  v-if="selectedRelations.outgoing.length > 0"
                  class="kg-rel-group"
                >
                  <span class="kg-rel-group__label">{{
                    t('plugin.ai:knowledgeGraph.outgoingRelations')
                  }}</span>
                  <button
                    v-for="(rel, idx) in selectedRelations.outgoing"
                    :key="`out-${rel.peer.id}-${rel.relation}-${idx}`"
                    type="button"
                    class="kg-rel-row"
                    @click="jumpToNode(rel.peer)"
                  >
                    <span class="kg-rel-row__dir">→</span>
                    <span
                      v-if="rel.relation"
                      class="kg-rel-row__type"
                    >
                      {{ rel.relation }}
                    </span>
                    <span
                      class="kg-rel-row__peer"
                      :title="rel.peer.name"
                    >
                      {{ rel.peer.name }}
                    </span>
                  </button>
                </div>

                <div
                  v-if="selectedRelations.incoming.length > 0"
                  class="kg-rel-group"
                >
                  <span class="kg-rel-group__label">{{
                    t('plugin.ai:knowledgeGraph.incomingRelations')
                  }}</span>
                  <button
                    v-for="(rel, idx) in selectedRelations.incoming"
                    :key="`in-${rel.peer.id}-${rel.relation}-${idx}`"
                    type="button"
                    class="kg-rel-row"
                    @click="jumpToNode(rel.peer)"
                  >
                    <span class="kg-rel-row__dir">←</span>
                    <span
                      v-if="rel.relation"
                      class="kg-rel-row__type"
                    >
                      {{ rel.relation }}
                    </span>
                    <span
                      class="kg-rel-row__peer"
                      :title="rel.peer.name"
                    >
                      {{ rel.peer.name }}
                    </span>
                  </button>
                </div>
              </div>
            </div>
          </template>

          <!-- Top Entities Ranking when no node selected -->
          <template v-else>
            <p class="kg-inspector-hint">
              {{ t('plugin.ai:knowledgeGraph.inspectorEmptyHint') }}
            </p>

            <div
              v-if="topEntities.length > 0"
              class="kg-top-list"
            >
              <button
                v-for="entity in topEntities"
                :key="entity.id"
                type="button"
                class="kg-top-row"
                @click="jumpToNode(entity)"
              >
                <span
                  class="kg-node-dot"
                  :style="{ backgroundColor: getNodeColor(entity.category) }"
                />
                <div class="kg-top-row__main">
                  <span
                    class="kg-top-row__name"
                    :title="entity.name"
                  >
                    {{ entity.name }}
                  </span>
                  <span class="kg-top-row__cat">{{ entity.category }}</span>
                </div>
                <span class="kg-top-row__score kb-tabular">
                  {{ entity.value }}
                </span>
              </button>
            </div>
          </template>
        </div>
      </aside>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import {
  Aim,
  ArrowLeft,
  Close,
  Connection,
  CopyDocument,
  InfoFilled,
  Loading,
  Refresh,
  Search,
  Share,
  WarningFilled,
  ZoomIn,
  ZoomOut,
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useI18n } from '../../../i18n'
import {
  getDocumentSubgraph,
  getKnowledgeGraph,
  getKnowledgeGraphNeighbors,
} from '../../../api/knowledge'
import { extractErrorMessage } from '../../../utils/knowledge/format'
import {
  GRAPH_HOPS_DEFAULT,
  GRAPH_HOPS_MAX,
  GRAPH_HOPS_MIN,
  GRAPH_TOP_K_DEFAULT,
  GRAPH_TOP_K_MAX,
  GRAPH_TOP_K_MIN,
  buildEChartsGraphOption,
  clampHops,
  clampTopK,
  getNodeRelations,
  normalizeGraphData,
} from '../../../utils/knowledge/graph'

const props = defineProps({
  datasetId: { type: String, default: '' },
  mode: {
    type: String,
    default: 'parent',
    validator: (v) => v === 'parent' || v === 'subgraph',
  },
  documentId: { type: String, default: '' },
  initialTopK: { type: Number, default: GRAPH_TOP_K_DEFAULT },
  initialHops: { type: Number, default: GRAPH_HOPS_DEFAULT },
  defaultInspectorOpen: { type: Boolean, default: true },
})

const { t } = useI18n()

const canvasRef = ref(null)
let chartInstance = null
let resizeObserver = null
let themeObserver = null
let requestSeq = 0
let topKTimer = null

const loading = ref(false)
const errorMessage = ref('')
const topK = ref(clampTopK(props.initialTopK))
const hops = ref(clampHops(props.initialHops))
const layout = ref('force')
const showEdgeLabels = ref(false)
const searchKeyword = ref('')
const hiddenCategories = ref(new Set())
const inspectorOpen = ref(props.defaultInspectorOpen)
const selectedNodeId = ref('')
const darkMode = ref(
  typeof document !== 'undefined' && document.documentElement.classList.contains('dark')
)

const navStack = ref([{ kind: 'root' }])
const graphData = ref(normalizeGraphData(null))

const currentEntry = computed(() => navStack.value[navStack.value.length - 1] || { kind: 'root' })
const isNeighborView = computed(() => currentEntry.value.kind === 'neighbor')
const activeFocusVid = computed(() =>
  currentEntry.value.kind === 'neighbor' ? currentEntry.value.vid : ''
)

const visibleTrail = computed(() => {
  const rootLabel =
    props.mode === 'subgraph'
      ? t('plugin.ai:knowledgeGraph.subgraphBadge')
      : t('plugin.ai:knowledgeGraph.parentGraphBadge')
  const all = navStack.value.map((entry, idx) => ({
    key: `${idx}-${entry.kind === 'root' ? 'root' : entry.vid}`,
    stackIndex: idx,
    label: entry.kind === 'root' ? rootLabel : entry.name || entry.vid,
  }))
  if (all.length <= 5) return all
  return [all[0], ...all.slice(-4)]
})

const visibleNodeCount = computed(() => {
  const hidden = hiddenCategories.value
  const focusId = activeFocusVid.value
  const query = searchKeyword.value.trim().toLowerCase()
  return graphData.value.nodes.filter((node) => {
    if (hidden.has(node.category) && node.id !== focusId) return false
    if (!query) return true
    return (
      node.name.toLowerCase().includes(query) ||
      node.category.toLowerCase().includes(query) ||
      node.description.toLowerCase().includes(query)
    )
  }).length
})

const selectedNode = computed(() => {
  if (!selectedNodeId.value) return null
  return graphData.value.nodes.find((n) => n.id === selectedNodeId.value) || null
})

const selectedRelations = computed(() => {
  if (!selectedNode.value) return { outgoing: [], incoming: [], total: 0 }
  return getNodeRelations(selectedNode.value.id, graphData.value.nodes, graphData.value.links)
})

const topEntities = computed(() => {
  const query = searchKeyword.value.trim().toLowerCase()
  const hidden = hiddenCategories.value
  return graphData.value.nodes
    .filter((node) => {
      if (hidden.has(node.category)) return false
      if (!query) return true
      return (
        node.name.toLowerCase().includes(query) ||
        node.category.toLowerCase().includes(query) ||
        node.description.toLowerCase().includes(query)
      )
    })
    .slice()
    .sort((a, b) => (b.detail?.pagerank || 0) - (a.detail?.pagerank || 0) || b.value - a.value)
    .slice(0, 30)
})

const emptyStateContent = computed(() => {
  if (graphData.value.nodes.length > 0) {
    return {
      title: t('plugin.ai:knowledgeGraph.filteredEmptyTitle'),
      desc: t('plugin.ai:knowledgeGraph.filteredEmptyDesc'),
    }
  }
  if (isNeighborView.value) {
    return {
      title: t('plugin.ai:knowledgeGraph.emptyNeighborTitle'),
      desc: t('plugin.ai:knowledgeGraph.emptyNeighborDesc', { vid: activeFocusVid.value }),
    }
  }
  if (props.mode === 'subgraph') {
    return {
      title: t('plugin.ai:knowledgeGraph.emptySubgraphTitle'),
      desc: t('plugin.ai:knowledgeGraph.emptySubgraphDesc'),
    }
  }
  return {
    title: t('plugin.ai:knowledgeGraph.emptyParentTitle'),
    desc: t('plugin.ai:knowledgeGraph.emptyParentDesc'),
  }
})

function getNodeColor(category) {
  return graphData.value.categoryColorMap.get(category) || '#2563eb'
}

function ensureChart() {
  const el = canvasRef.value
  if (!el || el.clientWidth === 0 || el.clientHeight === 0) return null
  if (!chartInstance) {
    chartInstance = echarts.init(el)
    chartInstance.on('click', handleChartClick)
  }
  return chartInstance
}

function renderChart() {
  const chart = ensureChart()
  if (!chart) return
  if (graphData.value.nodes.length === 0) {
    chart.clear()
    return
  }
  const option = buildEChartsGraphOption(graphData.value, {
    layout: layout.value,
    showEdgeLabels: showEdgeLabels.value,
    hiddenCategories: hiddenCategories.value,
    searchKeyword: searchKeyword.value,
    focusNodeId: activeFocusVid.value,
    selectedNodeId: selectedNodeId.value,
    darkMode: darkMode.value,
    labels: {
      category: t('plugin.ai:knowledgeGraph.tooltipCategory'),
      pagerank: t('plugin.ai:knowledgeGraph.tooltipPagerank'),
      hop: t('plugin.ai:knowledgeGraph.tooltipHop'),
      relation: t('plugin.ai:knowledgeGraph.tooltipRelation'),
      clickToJump: t('plugin.ai:knowledgeGraph.tooltipClickToJump', { hops: hops.value }),
    },
  })
  chart.setOption(option, true)
}

function handleChartClick(params) {
  if (params?.dataType !== 'node') return
  const node = params.data?.rawNode
  if (!node?.id) return
  if (isNeighborView.value && activeFocusVid.value === node.id) {
    selectedNodeId.value = node.id
    inspectorOpen.value = true
    return
  }
  jumpToNode(node)
}

async function loadCurrentView() {
  if (!props.datasetId) {
    graphData.value = normalizeGraphData(null)
    errorMessage.value = ''
    selectedNodeId.value = ''
    renderChart()
    return
  }
  if (props.mode === 'subgraph' && !props.documentId && !isNeighborView.value) {
    graphData.value = normalizeGraphData(null)
    renderChart()
    return
  }

  const seq = ++requestSeq
  loading.value = true
  errorMessage.value = ''

  try {
    let res
    const entry = currentEntry.value
    if (entry.kind === 'neighbor') {
      res = await getKnowledgeGraphNeighbors(props.datasetId, {
        vid: entry.vid,
        entityType: entry.entityType || undefined,
        hops: hops.value,
      })
    } else if (props.mode === 'subgraph') {
      res = await getDocumentSubgraph(props.datasetId, props.documentId, {
        topK: topK.value,
      })
    } else {
      res = await getKnowledgeGraph(props.datasetId, {
        topK: topK.value,
      })
    }

    if (seq !== requestSeq) return
    const normalized = normalizeGraphData(res?.data)
    graphData.value = normalized
    hiddenCategories.value = new Set()

    if (entry.kind === 'neighbor') {
      const center = normalized.nodes.find((n) => n.id === entry.vid)
      selectedNodeId.value = center ? center.id : normalized.nodes[0]?.id || ''
    } else if (
      selectedNodeId.value &&
      !normalized.nodes.some((n) => n.id === selectedNodeId.value)
    ) {
      selectedNodeId.value = ''
    }

    await nextTick()
    renderChart()
  } catch (error) {
    if (seq !== requestSeq) return
    const fallback = isNeighborView.value
      ? t('plugin.ai:knowledgeGraph.loadNeighborsFailed')
      : t('plugin.ai:knowledgeGraph.loadGraphFailed')
    errorMessage.value = extractErrorMessage(error, fallback)
  } finally {
    if (seq === requestSeq) {
      loading.value = false
    }
  }
}

function jumpToNode(node) {
  if (!node?.id || !props.datasetId) return
  const nextEntry = {
    kind: 'neighbor',
    vid: node.id,
    name: node.name || node.id,
    entityType: node.detail?.entityType || node.category || '',
  }
  const top = currentEntry.value
  if (top.kind !== 'neighbor' || top.vid !== nextEntry.vid) {
    navStack.value = [...navStack.value, nextEntry]
  }
  selectedNodeId.value = nextEntry.vid
  inspectorOpen.value = true
  searchKeyword.value = ''
  loadCurrentView()
}

function jumpToHistory(index) {
  if (index < 0 || index >= navStack.value.length) return
  if (index === navStack.value.length - 1) return
  navStack.value = navStack.value.slice(0, index + 1)
  if (index === 0) {
    selectedNodeId.value = ''
  } else {
    selectedNodeId.value = navStack.value[index].vid || ''
  }
  loadCurrentView()
}

function goBack() {
  if (navStack.value.length <= 1) return
  jumpToHistory(navStack.value.length - 2)
}

function resetToRoot() {
  navStack.value = [{ kind: 'root' }]
  selectedNodeId.value = ''
  searchKeyword.value = ''
  hiddenCategories.value = new Set()
  loadCurrentView()
}

function refresh() {
  loadCurrentView()
}

function handleHopsChange(val) {
  const next = clampHops(val, hops.value)
  if (next === hops.value) return
  hops.value = next
  if (isNeighborView.value) {
    loadCurrentView()
  } else {
    renderChart()
  }
}

function blurOnEnter(event) {
  if (event?.isComposing) return
  event?.target?.blur?.()
}

function handleTopKChange(val) {
  const next = clampTopK(val, topK.value)
  if (next === topK.value) return
  topK.value = next
  if (topKTimer) clearTimeout(topKTimer)
  topKTimer = setTimeout(() => {
    if (!isNeighborView.value) {
      loadCurrentView()
    }
  }, 280)
}

function toggleCategory(catName) {
  const next = new Set(hiddenCategories.value)
  if (next.has(catName)) {
    next.delete(catName)
  } else {
    next.add(catName)
  }
  hiddenCategories.value = next
}

function resetCategories() {
  hiddenCategories.value = new Set()
}

function clearLocalFilters() {
  searchKeyword.value = ''
  hiddenCategories.value = new Set()
}

function zoomBy(factor) {
  const chart = ensureChart()
  if (!chart) return
  const option = chart.getOption()
  const currentZoom = option?.series?.[0]?.zoom || 1
  const nextZoom = Math.min(5, Math.max(0.15, Number(currentZoom) * factor))
  chart.setOption({ series: [{ zoom: nextZoom }] })
}

function resetView() {
  const chart = ensureChart()
  if (!chart) return
  chart.setOption({ series: [{ zoom: 1, center: null }] })
  chart.resize()
}

async function copyNodeId(text) {
  try {
    await navigator.clipboard.writeText(text || '')
    ElMessage.success(t('plugin.ai:copied'))
  } catch {
    ElMessage.error(t('plugin.ai:copyFailed'))
  }
}

watch(
  () => [props.datasetId, props.documentId, props.mode],
  () => {
    navStack.value = [{ kind: 'root' }]
    selectedNodeId.value = ''
    searchKeyword.value = ''
    hiddenCategories.value = new Set()
    loadCurrentView()
  },
  { immediate: true }
)

watch([layout, showEdgeLabels, searchKeyword, hiddenCategories, selectedNodeId, darkMode], () => {
  renderChart()
})

watch(inspectorOpen, async () => {
  await nextTick()
  chartInstance?.resize()
})

onMounted(() => {
  if (typeof ResizeObserver !== 'undefined' && canvasRef.value) {
    resizeObserver = new ResizeObserver(() => {
      if (!canvasRef.value) return
      if (canvasRef.value.clientWidth > 0 && canvasRef.value.clientHeight > 0) {
        if (!chartInstance) {
          renderChart()
        } else {
          chartInstance.resize()
        }
      }
    })
    resizeObserver.observe(canvasRef.value)
  }
  if (typeof MutationObserver !== 'undefined' && typeof document !== 'undefined') {
    themeObserver = new MutationObserver(() => {
      darkMode.value = document.documentElement.classList.contains('dark')
    })
    themeObserver.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ['class'],
    })
  }
})

onBeforeUnmount(() => {
  if (topKTimer) clearTimeout(topKTimer)
  resizeObserver?.disconnect()
  themeObserver?.disconnect()
  if (chartInstance) {
    chartInstance.dispose()
    chartInstance = null
  }
})

defineExpose({
  refresh,
  resetToRoot,
})
</script>

<style scoped>
.kg-explorer {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  background: var(--kb-canvas);
}

.kg-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 12px;
  padding: 10px 16px;
  border-bottom: 1px solid var(--kb-border);
  background: var(--kb-surface);
}

.kg-toolbar__nav,
.kg-toolbar__controls {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  min-width: 0;
}

.kg-mode-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 9px;
  border-radius: var(--kb-radius-pill);
  font-size: 12px;
  font-weight: 600;
  flex-shrink: 0;
}

.kg-mode-pill.is-root {
  background: var(--kb-fill);
  color: var(--kb-ink-secondary);
  border: 1px solid var(--kb-border);
}

.kg-mode-pill.is-neighbor {
  background: var(--kb-accent-soft);
  color: var(--kb-accent);
  border: 1px solid var(--kb-accent-border);
}

.kg-breadcrumbs {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  max-width: 380px;
  overflow: hidden;
  font-size: 12px;
}

.kg-breadcrumbs__sep {
  color: var(--kb-muted);
  opacity: 0.55;
}

.kg-breadcrumbs__item {
  max-width: 110px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  border: none;
  background: transparent;
  padding: 2px 5px;
  border-radius: var(--kb-radius-xs);
  color: var(--kb-muted);
  font-size: 12px;
  cursor: pointer;
  transition:
    background-color 140ms var(--kb-ease),
    color 140ms var(--kb-ease);
}

.kg-breadcrumbs__item:hover {
  background: var(--kb-fill);
  color: var(--kb-text);
}

.kg-breadcrumbs__item.is-current {
  color: var(--kb-text);
  font-weight: 600;
  cursor: default;
}

.kg-search-input {
  width: 170px;
}

.kg-control-group {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.kg-control-label {
  font-size: 12px;
  color: var(--kb-muted);
  white-space: nowrap;
}

.kg-hops-input {
  width: 78px;
}

.kg-topk-input {
  width: 96px;
}

.kg-layout-switch {
  display: inline-flex;
  padding: 2px;
  border-radius: var(--kb-radius-xs);
  background: var(--kb-fill);
  border: 1px solid var(--kb-border);
}

.kg-seg-btn {
  border: none;
  background: transparent;
  color: var(--kb-muted);
  font-size: 12px;
  font-weight: 500;
  padding: 3px 9px;
  border-radius: 4px;
  cursor: pointer;
  transition:
    background-color 140ms var(--kb-ease),
    color 140ms var(--kb-ease);
}

.kg-seg-btn.is-active {
  background: var(--kb-surface);
  color: var(--kb-text);
  box-shadow: var(--kb-shadow-xs);
}

.kg-edge-toggle {
  margin-right: 0;
}

.kg-meta-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 14px;
  padding: 7px 16px;
  border-bottom: 1px solid var(--kb-border);
  background: var(--kb-fill-subtle);
}

.kg-summary-pills {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.kg-stat-chip {
  padding: 2px 8px;
  border-radius: var(--kb-radius-pill);
  background: var(--kb-surface);
  border: 1px solid var(--kb-border);
  font-size: 11.5px;
  font-weight: 500;
  color: var(--kb-ink-secondary);
}

.kg-category-strip {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  min-width: 0;
}

.kg-cat-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 8px;
  border-radius: var(--kb-radius-pill);
  border: 1px solid var(--kb-border);
  background: var(--kb-surface);
  color: var(--kb-ink-secondary);
  font-size: 11.5px;
  cursor: pointer;
  transition:
    opacity 140ms var(--kb-ease),
    border-color 140ms var(--kb-ease);
}

.kg-cat-chip:hover {
  border-color: var(--kb-border-strong);
}

.kg-cat-chip.is-hidden {
  opacity: 0.42;
  text-decoration: line-through;
}

.kg-cat-chip__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.kg-cat-chip__count {
  color: var(--kb-muted);
  font-size: 11px;
}

.kg-cat-reset {
  border: none;
  background: transparent;
  color: var(--kb-accent);
  font-size: 11.5px;
  font-weight: 500;
  cursor: pointer;
  padding: 2px 4px;
}

.kg-error-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 8px 16px;
  background: var(--kb-danger-soft);
  border-bottom: 1px solid color-mix(in srgb, var(--kb-danger) 28%, var(--kb-border));
  color: var(--kb-danger);
  font-size: 12.5px;
}

.kg-error-strip__left {
  display: flex;
  align-items: center;
  gap: 7px;
}

.kg-stage {
  flex: 1;
  min-height: 0;
  display: flex;
  overflow: hidden;
}

.kg-canvas-wrap {
  position: relative;
  flex: 1;
  min-width: 0;
  min-height: 360px;
  background: radial-gradient(
      circle at 1px 1px,
      color-mix(in srgb, var(--kb-muted) 18%, transparent) 1px,
      transparent 0
    )
    0 0 / 22px 22px;
}

.kg-canvas {
  width: 100%;
  height: 100%;
}

.kg-canvas-hud {
  position: absolute;
  left: 14px;
  bottom: 14px;
  display: flex;
  align-items: center;
  gap: 10px;
  pointer-events: none;
}

.kg-zoom-bar {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 3px;
  border-radius: var(--kb-radius-sm);
  border: 1px solid var(--kb-border-strong);
  background: color-mix(in srgb, var(--kb-surface) 92%, transparent);
  backdrop-filter: blur(8px);
  box-shadow: var(--kb-shadow-xs);
  pointer-events: auto;
}

.kg-hud-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border: none;
  border-radius: var(--kb-radius-xs);
  background: transparent;
  color: var(--kb-ink-secondary);
  cursor: pointer;
  transition:
    background-color 140ms var(--kb-ease),
    color 140ms var(--kb-ease);
}

.kg-hud-btn:hover {
  background: var(--kb-fill);
  color: var(--kb-text);
}

.kg-jump-tip {
  padding: 5px 10px;
  border-radius: var(--kb-radius-pill);
  border: 1px solid var(--kb-border);
  background: color-mix(in srgb, var(--kb-surface) 88%, transparent);
  backdrop-filter: blur(8px);
  color: var(--kb-muted);
  font-size: 11.5px;
}

.kg-empty-overlay,
.kg-loading-overlay {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}

.kg-empty-overlay {
  padding: 24px;
  pointer-events: none;
}

.kg-empty-card {
  max-width: 380px;
  padding: 24px 26px;
  border-radius: var(--kb-radius-lg);
  border: 1px solid var(--kb-border);
  background: var(--kb-surface);
  box-shadow: var(--kb-shadow-sm);
  text-align: center;
  pointer-events: auto;
}

.kg-empty-card__icon {
  color: var(--kb-muted);
  opacity: 0.6;
  margin-bottom: 10px;
}

.kg-empty-card__title {
  margin: 0 0 6px;
  font-size: 14.5px;
  font-weight: 600;
  color: var(--kb-text);
}

.kg-empty-card__desc {
  margin: 0 0 14px;
  font-size: 12.5px;
  color: var(--kb-muted);
  line-height: 1.55;
}

.kg-empty-card__actions {
  display: flex;
  justify-content: center;
  gap: 8px;
}

.kg-loading-overlay {
  background: color-mix(in srgb, var(--kb-canvas) 62%, transparent);
  backdrop-filter: blur(2px);
  color: var(--kb-accent);
  z-index: 4;
}

.kg-inspector {
  width: 304px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  border-left: 1px solid var(--kb-border);
  background: var(--kb-surface);
  min-height: 0;
}

.kg-inspector__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 11px 14px;
  border-bottom: 1px solid var(--kb-border);
}

.kg-inspector__title {
  margin: 0;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--kb-text);
}

.kg-inspector__body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.kg-node-hero {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px;
  border-radius: var(--kb-radius-md);
  border: 1px solid var(--kb-border);
  background: var(--kb-fill-subtle);
}

.kg-node-hero__head {
  display: flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
}

.kg-node-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  flex-shrink: 0;
}

.kg-node-hero__name {
  flex: 1;
  min-width: 0;
  font-size: 14px;
  font-weight: 600;
  color: var(--kb-text);
  word-break: break-word;
}

.kg-node-hero__badges {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.kg-pill {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: var(--kb-radius-pill);
  background: var(--kb-fill);
  color: var(--kb-ink-secondary);
  font-size: 11.5px;
  font-weight: 500;
}

.kg-pill.is-accent {
  background: var(--kb-accent-soft);
  color: var(--kb-accent);
}

.kg-node-hero__jump {
  width: 100%;
  margin-top: 2px;
}

.kg-metrics-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.kg-metric-box {
  padding: 9px 10px;
  border-radius: var(--kb-radius-sm);
  border: 1px solid var(--kb-border);
  background: var(--kb-fill-subtle);
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.kg-metric-box__label {
  font-size: 11px;
  color: var(--kb-muted);
}

.kg-metric-box__value {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--kb-text);
}

.kg-inspector-section {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.kg-inspector-section__label {
  font-size: 12px;
  font-weight: 600;
  color: var(--kb-ink-secondary);
}

.kg-node-desc {
  margin: 0;
  padding: 10px 11px;
  border-radius: var(--kb-radius-sm);
  background: var(--kb-fill-subtle);
  border: 1px solid var(--kb-border);
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--kb-ink-secondary);
  white-space: pre-wrap;
  word-break: break-word;
}

.kg-rel-empty {
  font-size: 12px;
  color: var(--kb-muted);
}

.kg-rel-groups {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.kg-rel-group {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.kg-rel-group__label {
  font-size: 11px;
  color: var(--kb-muted);
  font-weight: 500;
}

.kg-rel-row {
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  padding: 6px 8px;
  border: 1px solid var(--kb-border);
  border-radius: var(--kb-radius-xs);
  background: var(--kb-canvas);
  color: var(--kb-text);
  font-size: 12px;
  text-align: left;
  cursor: pointer;
  transition:
    border-color 140ms var(--kb-ease),
    background-color 140ms var(--kb-ease);
}

.kg-rel-row:hover {
  border-color: var(--kb-accent-border);
  background: var(--kb-accent-soft);
}

.kg-rel-row__dir {
  color: var(--kb-accent);
  font-weight: 700;
  flex-shrink: 0;
}

.kg-rel-row__type {
  padding: 0 5px;
  border-radius: 4px;
  background: var(--kb-fill);
  color: var(--kb-muted);
  font-family: var(--kb-mono);
  font-size: 10.5px;
  flex-shrink: 0;
  max-width: 100px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kg-rel-row__peer {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-weight: 500;
}

.kg-inspector-hint {
  margin: 0;
  font-size: 12.5px;
  color: var(--kb-muted);
  line-height: 1.55;
}

.kg-top-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.kg-top-row {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 7px 9px;
  border: 1px solid transparent;
  border-radius: var(--kb-radius-sm);
  background: var(--kb-fill-subtle);
  text-align: left;
  cursor: pointer;
  transition:
    border-color 140ms var(--kb-ease),
    background-color 140ms var(--kb-ease);
}

.kg-top-row:hover {
  border-color: var(--kb-accent-border);
  background: var(--kb-accent-soft);
}

.kg-top-row__main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.kg-top-row__name {
  font-size: 12.5px;
  font-weight: 500;
  color: var(--kb-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kg-top-row__cat {
  font-size: 11px;
  color: var(--kb-muted);
}

.kg-top-row__score {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--kb-accent);
  flex-shrink: 0;
}

@media (max-width: 960px) {
  .kg-inspector {
    position: absolute;
    right: 0;
    top: 0;
    bottom: 0;
    z-index: 6;
    box-shadow: var(--kb-shadow-md);
  }

  .kg-stage {
    position: relative;
  }

  .kg-hide-sm {
    display: none;
  }
}
</style>
