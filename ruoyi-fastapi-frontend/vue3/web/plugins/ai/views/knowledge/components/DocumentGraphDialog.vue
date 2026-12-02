<template>
  <el-dialog
    :model-value="modelValue"
    :width="fullscreen ? '100vw' : 'min(1220px, 92vw)'"
    :fullscreen="fullscreen"
    top="4vh"
    class="kb-dialog kg-subgraph-dialog"
    destroy-on-close
    @update:model-value="handleClose"
  >
    <template #header>
      <div class="kg-dialog-header">
        <div class="kg-dialog-header__left">
          <span
            class="kg-dialog-header__title"
            :title="dialogTitle"
          >
            {{ dialogTitle }}
          </span>
          <el-tag
            v-if="statusData"
            size="small"
            :type="statusMeta.tone"
            effect="light"
          >
            {{ t('plugin.ai:knowledgeGraph.status.' + statusMeta.key) }}
          </el-tag>
          <span
            v-if="statusData?.updatedAt"
            class="kg-dialog-header__time kb-tabular"
          >
            {{
              t('plugin.ai:knowledgeGraph.extractionUpdatedAt', {
                time: formatDateTime(statusData.updatedAt),
              })
            }}
          </span>
        </div>

        <div class="kg-dialog-header__actions">
          <el-tooltip
            :content="t('plugin.ai:knowledgeGraph.toggleFullscreen')"
            placement="bottom"
          >
            <el-button
              size="small"
              text
              circle
              :aria-label="t('plugin.ai:knowledgeGraph.toggleFullscreen')"
              @click="fullscreen = !fullscreen"
            >
              <el-icon><FullScreen /></el-icon>
            </el-button>
          </el-tooltip>
        </div>
      </div>
    </template>

    <div
      class="kg-dialog-body kb-workbench-theme"
      :class="{ 'is-fullscreen': fullscreen }"
    >
      <KnowledgeGraphExplorer
        v-if="modelValue && datasetId && document?.id"
        ref="explorerRef"
        :dataset-id="datasetId"
        :document-id="document.id"
        mode="subgraph"
        :default-inspector-open="true"
      >
        <template #banner>
          <div
            v-if="statusMeta.isExtracting"
            class="kg-status-banner is-extracting"
          >
            <el-icon class="is-loading"><Loading /></el-icon>
            <span>{{ t('plugin.ai:knowledgeGraph.extractingNotice') }}</span>
          </div>
          <div
            v-else-if="statusData?.kgraphStatus === 'FAILED'"
            class="kg-status-banner is-failed"
          >
            <el-icon><WarningFilled /></el-icon>
            <span>
              {{
                t('plugin.ai:knowledgeGraph.extractionFailedNotice', {
                  error: statusData.kgraphError || '—',
                })
              }}
            </span>
          </div>
        </template>
      </KnowledgeGraphExplorer>
    </div>
  </el-dialog>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { FullScreen, Loading, WarningFilled } from '@element-plus/icons-vue'
import { useI18n } from '../../../i18n'
import { getDocumentKgraphStatus } from '../../../api/knowledge'
import { formatDateTime } from '../../../utils/knowledge/format'
import { normalizeKgraphStatus } from '../../../utils/knowledge/graph'
import KnowledgeGraphExplorer from '../../knowledge-graph/components/KnowledgeGraphExplorer.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  datasetId: { type: String, default: '' },
  document: { type: Object, default: null },
})

const emit = defineEmits(['update:modelValue'])
const { t } = useI18n()

const explorerRef = ref(null)
const fullscreen = ref(false)
const statusData = ref(null)
let statusPollTimer = null

const dialogTitle = computed(() =>
  t('plugin.ai:knowledgeGraph.dialogTitle', {
    name: props.document?.name || props.document?.id || '',
  })
)

const statusMeta = computed(() => normalizeKgraphStatus(statusData.value?.kgraphStatus))

function stopStatusPolling() {
  if (statusPollTimer) {
    clearTimeout(statusPollTimer)
    statusPollTimer = null
  }
}

async function fetchStatus({ refreshGraphOnSuccess = false } = {}) {
  if (!props.modelValue || !props.datasetId || !props.document?.id) return
  const prevStatus = statusData.value?.kgraphStatus || ''
  try {
    const res = await getDocumentKgraphStatus(props.datasetId, props.document.id)
    const next = res?.data || null
    statusData.value = next
    const meta = normalizeKgraphStatus(next?.kgraphStatus)
    if (meta.isExtracting) {
      stopStatusPolling()
      statusPollTimer = setTimeout(() => {
        fetchStatus({ refreshGraphOnSuccess: true })
      }, 3500)
    } else if (
      refreshGraphOnSuccess &&
      prevStatus === 'EXTRACTING' &&
      next?.kgraphStatus === 'SUCCESS'
    ) {
      explorerRef.value?.refresh()
    }
  } catch {
    // status endpoint failure should not block viewing the subgraph
  }
}

function handleClose(val) {
  if (!val) {
    stopStatusPolling()
    fullscreen.value = false
  }
  emit('update:modelValue', val)
}

watch(
  () => [props.modelValue, props.datasetId, props.document?.id],
  ([open]) => {
    stopStatusPolling()
    if (!open) {
      statusData.value = null
      fullscreen.value = false
      return
    }
    statusData.value = null
    fetchStatus()
  }
)

onBeforeUnmount(() => {
  stopStatusPolling()
})
</script>

<style scoped>
.kg-dialog-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding-right: 28px;
}

.kg-dialog-header__left {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  min-width: 0;
}

.kg-dialog-header__title {
  font-size: 15px;
  font-weight: 600;
  color: var(--kb-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 520px;
}

.kg-dialog-header__time {
  font-size: 11.5px;
  color: var(--kb-muted);
}

.kg-dialog-header__actions {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}

.kg-dialog-body {
  height: min(74vh, 720px);
  display: flex;
  flex-direction: column;
  margin: -18px -22px;
}

.kg-dialog-body.is-fullscreen {
  height: calc(100vh - 64px);
}

.kg-status-banner {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 16px;
  font-size: 12.5px;
  border-bottom: 1px solid var(--kb-border);
}

.kg-status-banner.is-extracting {
  background: var(--kb-accent-soft);
  color: var(--kb-accent);
}

.kg-status-banner.is-failed {
  background: var(--kb-danger-soft);
  color: var(--kb-danger);
}
</style>
