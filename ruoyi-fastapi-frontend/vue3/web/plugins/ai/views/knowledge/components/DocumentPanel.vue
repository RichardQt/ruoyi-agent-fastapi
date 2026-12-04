<template>
  <div class="kb-docs">
    <div
      v-if="!dataset.canManage"
      class="kb-readonly-banner"
    >
      <el-icon><InfoFilled /></el-icon>
      <span>
        {{ t('plugin.ai:knowledgeBase.readOnlyBanner', { owner: dataset.ownerUserName }) }}
      </span>
    </div>

    <div class="kb-docs__toolbar">
      <div class="kb-docs__filters">
        <el-input
          :model-value="keywords"
          :placeholder="t('plugin.ai:knowledgeBase.searchDocsPlaceholder')"
          clearable
          size="default"
          style="width: 240px"
          @update:model-value="$emit('update:keywords', $event)"
          @keyup.enter="$emit('search')"
          @clear="$emit('search')"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <el-select
          :model-value="statusFilter"
          :placeholder="t('plugin.ai:knowledgeBase.statusFilterPlaceholder')"
          clearable
          style="width: 140px"
          @update:model-value="
            (val) => {
              $emit('update:statusFilter', val || '')
              $emit('search')
            }
          "
        >
          <el-option
            v-for="opt in DOCUMENT_STATUS_OPTIONS"
            :key="opt.value"
            :label="t('plugin.ai:' + opt.labelKey)"
            :value="opt.value"
          />
        </el-select>

        <el-button
          text
          :loading="loading"
          @click="$emit('refresh')"
        >
          <el-icon><Refresh /></el-icon>
          <span>{{ t('plugin.ai:knowledgeBase.refresh') }}</span>
        </el-button>

        <span
          v-if="hasRunningDocs"
          class="kb-polling-badge"
        >
          <span class="kb-polling-badge__dot" />
          <span>{{ t('plugin.ai:knowledgeBase.autoPollingActive') }}</span>
        </span>
      </div>

      <div
        v-if="dataset.canManage"
        class="kb-docs__actions"
      >
        <template v-if="selectedDocs.length > 0">
          <el-button
            size="default"
            @click="$emit('parse', selectedDocIds)"
          >
            <el-icon><VideoPlay /></el-icon>
            <span>{{
              t('plugin.ai:knowledgeBase.batchParse', { count: selectedDocs.length })
            }}</span>
          </el-button>
          <el-button
            size="default"
            @click="$emit('stop-parse', selectedDocIds)"
          >
            <el-icon><VideoPause /></el-icon>
            <span>{{ t('plugin.ai:knowledgeBase.batchStopParse') }}</span>
          </el-button>
          <el-button
            type="danger"
            plain
            size="default"
            @click="$emit('delete', selectedDocIds)"
          >
            <el-icon><Delete /></el-icon>
            <span>{{ t('plugin.ai:knowledgeBase.batchDelete') }}</span>
          </el-button>
        </template>

        <el-button
          type="primary"
          @click="$emit('open-upload')"
        >
          <el-icon><Upload /></el-icon>
          <span>{{ t('plugin.ai:knowledgeBase.uploadDocument') }}</span>
        </el-button>
      </div>
    </div>

    <div class="kb-docs__table-wrap">
      <div
        v-if="loading && documents.length === 0"
        class="kb-table-skeleton"
        aria-hidden="true"
      >
        <div
          v-for="n in 5"
          :key="n"
          class="kb-table-skeleton__row"
        />
      </div>

      <div
        v-else-if="documents.length === 0"
        class="kb-docs__empty"
      >
        <el-icon
          class="kb-docs__empty-icon"
          :size="34"
        >
          <Document />
        </el-icon>
        <p class="kb-docs__empty-title">
          {{
            keywords || statusFilter
              ? t('plugin.ai:knowledgeBase.noMatchingDocs')
              : t('plugin.ai:knowledgeBase.noDocsYet')
          }}
        </p>
        <p class="kb-docs__empty-desc">
          {{
            dataset.canManage
              ? t('plugin.ai:knowledgeBase.noDocsGuideManage')
              : t('plugin.ai:knowledgeBase.noDocsGuideReadonly')
          }}
        </p>
        <el-button
          v-if="dataset.canManage && !keywords && !statusFilter"
          type="primary"
          @click="$emit('open-upload')"
        >
          <el-icon><Upload /></el-icon>
          <span>{{ t('plugin.ai:knowledgeBase.uploadDocument') }}</span>
        </el-button>
      </div>

      <el-table
        v-else
        :data="documents"
        row-key="id"
        class="kb-docs__table"
        @selection-change="handleSelectionChange"
      >
        <el-table-column
          v-if="dataset.canManage"
          type="selection"
          width="44"
        />

        <el-table-column
          :label="t('plugin.ai:knowledgeBase.colDocName')"
          min-width="240"
          show-overflow-tooltip
        >
          <template #default="{ row }">
            <div class="kb-doc-name">
              <span class="kb-ext-badge">{{ getFileExtension(row.name, row.suffix) }}</span>
              <span class="kb-doc-name__text">{{ row.name }}</span>
            </div>
          </template>
        </el-table-column>

        <el-table-column
          :label="t('plugin.ai:knowledgeBase.colSize')"
          width="96"
          align="right"
        >
          <template #default="{ row }">
            <span class="kb-tabular kb-cell-muted">{{ formatBytes(row.size) }}</span>
          </template>
        </el-table-column>

        <el-table-column
          :label="t('plugin.ai:knowledgeBase.colChunkMethod')"
          width="136"
          show-overflow-tooltip
        >
          <template #default="{ row }">
            <el-tag
              size="small"
              effect="plain"
              class="kb-method-tag"
              :title="row.chunkMethod || dataset.chunkMethod || 'naive'"
            >
              {{ chunkMethodLabel(row.chunkMethod || dataset.chunkMethod) }}
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column
          :label="t('plugin.ai:knowledgeBase.colParseStatus')"
          width="196"
        >
          <template #default="{ row }">
            <div class="kb-status-cell">
              <el-tooltip
                :disabled="!latestStageText(row)"
                :content="latestStageText(row)"
                placement="top"
              >
                <el-tag
                  size="small"
                  :type="statusMeta(row.run).tone"
                  effect="light"
                  class="kb-status-tag"
                  @click="$emit('inspect-detail', row)"
                >
                  {{ t('plugin.ai:knowledgeBase.docStatus.' + statusMeta(row.run).key) }}
                  <template v-if="isProgressVisible(row)">
                    · {{ displayPercent(row) }}%
                  </template>
                </el-tag>
              </el-tooltip>
              <el-progress
                v-if="isProgressVisible(row)"
                :percentage="displayPercent(row)"
                :status="finishingMap[row.id] ? 'success' : undefined"
                :striped="!finishingMap[row.id]"
                :striped-flow="!finishingMap[row.id]"
                :duration="10"
                :stroke-width="5"
                :show-text="false"
                class="kb-status-progress"
              />
              <span
                v-if="statusMeta(row.run).isRunning && latestStageText(row)"
                class="kb-status-stage"
                :title="latestStageText(row)"
              >
                {{ latestStageText(row) }}
              </span>
            </div>
          </template>
        </el-table-column>

        <el-table-column
          :label="t('plugin.ai:knowledgeBase.colChunks')"
          width="96"
          align="right"
        >
          <template #default="{ row }">
            <span class="kb-tabular">{{ formatCount(row.chunkCount) }}</span>
          </template>
        </el-table-column>

        <el-table-column
          :label="t('plugin.ai:knowledgeBase.colTokens')"
          width="96"
          align="right"
        >
          <template #default="{ row }">
            <span class="kb-tabular kb-cell-muted">{{ formatCount(row.tokenCount) }}</span>
          </template>
        </el-table-column>

        <el-table-column
          :label="t('plugin.ai:knowledgeBase.colUpdatedAt')"
          width="164"
        >
          <template #default="{ row }">
            <span class="kb-tabular kb-cell-muted">{{
              formatDateTime(row.updateDate || row.createDate)
            }}</span>
          </template>
        </el-table-column>

        <el-table-column
          :label="t('plugin.ai:actions')"
          :width="dataset.canManage ? 348 : 180"
          fixed="right"
        >
          <template #default="{ row }">
            <div class="kb-row-actions">
              <el-button
                link
                type="primary"
                size="small"
                @click="$emit('inspect-chunks', row)"
              >
                {{ t('plugin.ai:knowledgeBase.actionChunks') }}
              </el-button>
              <el-button
                link
                type="primary"
                size="small"
                @click="$emit('inspect-graph', row)"
              >
                {{ t('plugin.ai:knowledgeBase.actionGraph') }}
              </el-button>
              <el-button
                link
                size="small"
                @click="$emit('inspect-detail', row)"
              >
                {{ t('plugin.ai:knowledgeBase.actionDetail') }}
              </el-button>

              <template v-if="dataset.canManage">
                <el-button
                  v-if="statusMeta(row.run).isRunning"
                  link
                  type="warning"
                  size="small"
                  @click="$emit('stop-parse', [row.id])"
                >
                  {{ t('plugin.ai:knowledgeBase.actionStopParse') }}
                </el-button>
                <el-button
                  v-else
                  link
                  type="success"
                  size="small"
                  @click="$emit('parse', [row.id])"
                >
                  {{ t('plugin.ai:knowledgeBase.actionParse') }}
                </el-button>

                <el-tooltip
                  :disabled="!statusMeta(row.run).isRunning"
                  :content="t('plugin.ai:knowledgeBase.actionRechunkDisabledRunning')"
                  placement="top"
                >
                  <span class="kb-row-action-wrap">
                    <el-button
                      link
                      type="primary"
                      size="small"
                      :disabled="statusMeta(row.run).isRunning"
                      @click="$emit('rechunk', row)"
                    >
                      {{ t('plugin.ai:knowledgeBase.actionRechunk') }}
                    </el-button>
                  </span>
                </el-tooltip>

                <el-button
                  link
                  type="danger"
                  size="small"
                  @click="$emit('delete', [row.id])"
                >
                  {{ t('plugin.ai:delete') }}
                </el-button>
              </template>
            </div>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <div
      v-if="total > 0"
      class="kb-docs__pager"
    >
      <el-pagination
        :current-page="page"
        :page-size="pageSize"
        :total="total"
        :page-sizes="[10, 20, 50, 100]"
        layout="total, sizes, prev, pager, next"
        background
        @current-change="$emit('update:page', $event)"
        @size-change="$emit('update:pageSize', $event)"
      />
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import {
  Delete,
  Document,
  InfoFilled,
  Refresh,
  Search,
  Upload,
  VideoPause,
  VideoPlay,
} from '@element-plus/icons-vue'
import { useI18n } from '../../../i18n'
import {
  DOCUMENT_STATUS_OPTIONS,
  computeSmoothProgress,
  extractLatestProgressLine,
  formatBytes,
  formatCount,
  formatDateTime,
  formatPercent,
  getChunkMethodOption,
  getFileExtension,
  normalizeRunStatus,
} from '../../../utils/knowledge/format'

const props = defineProps({
  dataset: { type: Object, required: true },
  documents: { type: Array, default: () => [] },
  total: { type: Number, default: 0 },
  page: { type: Number, default: 1 },
  pageSize: { type: Number, default: 20 },
  loading: { type: Boolean, default: false },
  keywords: { type: String, default: '' },
  statusFilter: { type: String, default: '' },
})

defineEmits([
  'update:keywords',
  'update:statusFilter',
  'update:page',
  'update:pageSize',
  'search',
  'refresh',
  'open-upload',
  'parse',
  'stop-parse',
  'rechunk',
  'delete',
  'inspect-chunks',
  'inspect-graph',
  'inspect-detail',
])

const { t } = useI18n()
const selectedDocs = ref([])
const smoothProgressMap = ref({})
const finishingMap = ref({})
const prevRunMap = new Map()
const finishTimers = new Map()
let creepTimer = null

const selectedDocIds = computed(() => selectedDocs.value.map((d) => d.id))
const hasRunningDocs = computed(() =>
  props.documents.some((doc) => normalizeRunStatus(doc.run).isRunning)
)

function stopCreepTimer() {
  if (creepTimer) {
    clearInterval(creepTimer)
    creepTimer = null
  }
}

function clearFinishTimer(docId) {
  const timer = finishTimers.get(docId)
  if (timer) {
    clearTimeout(timer)
    finishTimers.delete(docId)
  }
}

function resetProgressTracking() {
  stopCreepTimer()
  for (const timer of finishTimers.values()) {
    clearTimeout(timer)
  }
  finishTimers.clear()
  prevRunMap.clear()
  smoothProgressMap.value = {}
  finishingMap.value = {}
}

function stepRunningProgress() {
  const nextMap = { ...smoothProgressMap.value }
  let changed = false
  for (const doc of props.documents) {
    if (!normalizeRunStatus(doc.run).isRunning) continue
    const realPct = formatPercent(doc.progress)
    const current = nextMap[doc.id] ?? realPct
    const nextVal = computeSmoothProgress(current, realPct)
    if (nextVal !== current) {
      nextMap[doc.id] = nextVal
      changed = true
    }
  }
  if (changed) {
    smoothProgressMap.value = nextMap
  }
}

function syncCreepTimer() {
  if (hasRunningDocs.value) {
    if (!creepTimer) {
      creepTimer = setInterval(stepRunningProgress, 500)
    }
  } else {
    stopCreepTimer()
  }
}

watch(
  () => props.dataset?.id,
  () => {
    selectedDocs.value = []
    resetProgressTracking()
  }
)

watch(
  () => props.documents,
  (docs) => {
    const nextSmooth = { ...smoothProgressMap.value }
    const nextFinishing = { ...finishingMap.value }
    const activeIds = new Set()

    for (const doc of docs || []) {
      if (!doc?.id) continue
      activeIds.add(doc.id)
      const meta = normalizeRunStatus(doc.run)
      const prevKey = prevRunMap.get(doc.id)
      const realPct = formatPercent(doc.progress)

      if (meta.isRunning) {
        clearFinishTimer(doc.id)
        delete nextFinishing[doc.id]
        const prevDisplay = nextSmooth[doc.id] ?? 0
        nextSmooth[doc.id] = Math.max(prevDisplay, Math.min(92, Math.max(realPct, 1)))
      } else if (prevKey === 'running' && meta.key === 'done') {
        clearFinishTimer(doc.id)
        nextFinishing[doc.id] = true
        nextSmooth[doc.id] = 100
        const docId = doc.id
        const timer = setTimeout(() => {
          finishTimers.delete(docId)
          const updatedFinishing = { ...finishingMap.value }
          delete updatedFinishing[docId]
          finishingMap.value = updatedFinishing
          const updatedSmooth = { ...smoothProgressMap.value }
          delete updatedSmooth[docId]
          smoothProgressMap.value = updatedSmooth
        }, 650)
        finishTimers.set(doc.id, timer)
      } else if (!nextFinishing[doc.id]) {
        clearFinishTimer(doc.id)
        delete nextSmooth[doc.id]
      }
      prevRunMap.set(doc.id, meta.key)
    }

    for (const id of Object.keys(nextSmooth)) {
      if (!activeIds.has(id) && !nextFinishing[id]) {
        delete nextSmooth[id]
      }
    }

    smoothProgressMap.value = nextSmooth
    finishingMap.value = nextFinishing
    syncCreepTimer()
  },
  { deep: true, immediate: true }
)

onBeforeUnmount(() => {
  resetProgressTracking()
})

function statusMeta(run) {
  return normalizeRunStatus(run)
}

function isProgressVisible(row) {
  return statusMeta(row.run).isRunning || Boolean(finishingMap.value[row.id])
}

function displayPercent(row) {
  const val = smoothProgressMap.value[row.id]
  if (typeof val === 'number' && Number.isFinite(val)) {
    return Math.max(0, Math.min(100, Math.round(val)))
  }
  return formatPercent(row.progress)
}

function latestStageText(row) {
  return extractLatestProgressLine(row?.progressMsg)
}

function chunkMethodLabel(method) {
  const opt = getChunkMethodOption(method)
  if (opt) return t('plugin.ai:' + opt.labelKey)
  return method || 'naive'
}

function handleSelectionChange(rows) {
  selectedDocs.value = rows || []
}
</script>

<style scoped>
.kb-docs {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  gap: 12px;
}

.kb-readonly-banner {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 14px;
  border-radius: var(--kb-radius-sm);
  border: 1px solid var(--kb-border-strong);
  background: var(--kb-fill-subtle);
  color: var(--kb-ink-secondary);
  font-size: 13px;
}

.kb-docs__toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
}

.kb-docs__filters,
.kb-docs__actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.kb-polling-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 9px;
  border-radius: var(--kb-radius-pill);
  background: var(--kb-accent-soft);
  color: var(--kb-accent);
  font-size: 12px;
  font-weight: 500;
}

.kb-polling-badge__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--kb-accent);
  animation: kb-pulse 1.4s ease-in-out infinite;
}

@keyframes kb-pulse {
  0%,
  100% {
    opacity: 0.35;
  }
  50% {
    opacity: 1;
  }
}

.kb-docs__table-wrap {
  flex: 1;
  min-height: 0;
  overflow: auto;
  border: 1px solid var(--kb-border);
  border-radius: var(--kb-radius-md);
  background: var(--kb-surface);
}

.kb-docs__table {
  width: 100%;
}

.kb-table-skeleton {
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.kb-table-skeleton__row {
  height: 36px;
  border-radius: var(--kb-radius-xs);
  background: var(--kb-fill);
}

.kb-docs__empty {
  padding: 56px 20px;
  text-align: center;
  color: var(--kb-muted);
}

.kb-docs__empty-icon {
  opacity: 0.55;
  margin-bottom: 10px;
}

.kb-docs__empty-title {
  margin: 0 0 6px;
  font-size: 14.5px;
  font-weight: 600;
  color: var(--kb-text);
}

.kb-docs__empty-desc {
  margin: 0 0 16px;
  font-size: 13px;
}

.kb-doc-name {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.kb-ext-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 38px;
  padding: 1px 5px;
  border-radius: 4px;
  background: var(--kb-fill);
  border: 1px solid var(--kb-border);
  color: var(--kb-ink-secondary);
  font-family: var(--kb-mono);
  font-size: 10.5px;
  font-weight: 600;
  flex-shrink: 0;
}

.kb-doc-name__text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-weight: 500;
  color: var(--kb-text);
}

.kb-cell-muted {
  color: var(--kb-muted);
  font-size: 12.5px;
}

.kb-status-cell {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.kb-status-tag {
  align-self: flex-start;
  cursor: pointer;
}

.kb-status-progress {
  width: 148px;
}

.kb-status-progress :deep(.el-progress-bar__inner) {
  transition: width 480ms cubic-bezier(0.2, 0.8, 0.2, 1);
}

.kb-status-stage {
  max-width: 168px;
  font-size: 11px;
  line-height: 1.3;
  color: var(--kb-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kb-row-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.kb-row-action-wrap {
  display: inline-flex;
  align-items: center;
}

.kb-method-tag {
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
}

.kb-docs__pager {
  display: flex;
  justify-content: flex-end;
  padding-top: 2px;
}
</style>
