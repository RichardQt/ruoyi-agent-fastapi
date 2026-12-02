<template>
  <el-drawer
    :model-value="modelValue"
    :title="document?.name || t('plugin.ai:knowledgeBase.docInspectorTitle')"
    size="660px"
    class="kb-drawer"
    destroy-on-close
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div class="kb-drawer-body">
      <div class="kb-drawer-tabs">
        <button
          type="button"
          class="kb-drawer-tab"
          :class="{ 'is-active': activeTab === 'chunks' }"
          @click="activeTab = 'chunks'"
        >
          <span>{{ t('plugin.ai:knowledgeBase.drawerTabChunks') }}</span>
          <span class="kb-drawer-tab__badge kb-tabular">{{ total }}</span>
        </button>
        <button
          type="button"
          class="kb-drawer-tab"
          :class="{ 'is-active': activeTab === 'detail' }"
          @click="activeTab = 'detail'"
        >
          <span>{{ t('plugin.ai:knowledgeBase.drawerTabDetail') }}</span>
        </button>
      </div>

      <!-- Chunks Tab -->
      <div
        v-if="activeTab === 'chunks'"
        class="kb-drawer-pane"
      >
        <div class="kb-chunks-toolbar">
          <el-input
            v-model="localFilter"
            :placeholder="t('plugin.ai:knowledgeBase.filterChunksPlaceholder')"
            clearable
            size="small"
            style="max-width: 280px"
          >
            <template #prefix>
              <el-icon><Search /></el-icon>
            </template>
          </el-input>

          <el-button
            size="small"
            text
            :loading="loadingChunks"
            @click="fetchChunks"
          >
            <el-icon><Refresh /></el-icon>
            <span>{{ t('plugin.ai:knowledgeBase.refresh') }}</span>
          </el-button>
        </div>

        <div class="kb-chunks-list">
          <div
            v-if="loadingChunks && chunks.length === 0"
            class="kb-chunks-skeleton"
            aria-hidden="true"
          >
            <div
              v-for="n in 4"
              :key="n"
              class="kb-chunk-skel"
            />
          </div>

          <div
            v-else-if="filteredChunks.length === 0"
            class="kb-chunks-empty"
          >
            <p class="kb-chunks-empty__title">{{ t('plugin.ai:knowledgeBase.noChunksTitle') }}</p>
            <p class="kb-chunks-empty__desc">{{ t('plugin.ai:knowledgeBase.noChunksDesc') }}</p>
          </div>

          <article
            v-for="(chunk, idx) in filteredChunks"
            :key="chunk.id || idx"
            class="kb-chunk-card"
          >
            <header class="kb-chunk-card__head">
              <span class="kb-chunk-index kb-tabular">
                #{{ (page - 1) * pageSize + idx + 1 }}
              </span>
              <span
                class="kb-chunk-id"
                :title="chunk.id"
              >
                {{ chunk.id }}
              </span>
              <el-tag
                size="small"
                :type="chunk.available ? 'success' : 'info'"
                effect="light"
              >
                {{
                  chunk.available
                    ? t('plugin.ai:knowledgeBase.chunkEnabled')
                    : t('plugin.ai:knowledgeBase.chunkDisabled')
                }}
              </el-tag>
              <el-button
                link
                size="small"
                @click="copyText(chunk.content)"
              >
                <el-icon><CopyDocument /></el-icon>
                <span>{{ t('plugin.ai:copy') }}</span>
              </el-button>
            </header>

            <pre class="kb-chunk-card__content">{{ chunk.content }}</pre>

            <div
              v-if="chunk.importantKeywords?.length"
              class="kb-chunk-card__tags"
            >
              <el-tag
                v-for="kw in chunk.importantKeywords"
                :key="kw"
                size="small"
                effect="plain"
              >
                {{ kw }}
              </el-tag>
            </div>
          </article>
        </div>

        <div
          v-if="total > 0"
          class="kb-chunks-pager"
        >
          <el-pagination
            v-model:current-page="page"
            v-model:page-size="pageSize"
            :total="total"
            :page-sizes="[10, 20, 50]"
            layout="total, sizes, prev, pager, next"
            small
            background
            @current-change="fetchChunks"
            @size-change="handleSizeChange"
          />
        </div>
      </div>

      <!-- Detail & Parse Log Tab -->
      <div
        v-else
        class="kb-drawer-pane kb-detail-pane"
      >
        <div
          v-if="loadingDetail && !detailDoc"
          class="kb-chunks-skeleton"
        >
          <div class="kb-chunk-skel" />
          <div class="kb-chunk-skel" />
        </div>

        <template v-else-if="detailDoc">
          <el-descriptions
            :column="2"
            border
            size="small"
          >
            <el-descriptions-item
              :label="t('plugin.ai:knowledgeBase.docId')"
              :span="2"
            >
              <span class="kb-mono">{{ detailDoc.id }}</span>
            </el-descriptions-item>
            <el-descriptions-item :label="t('plugin.ai:knowledgeBase.colParseStatus')">
              <el-tag
                size="small"
                :type="normalizeRunStatus(detailDoc.run).tone"
                effect="light"
              >
                {{
                  t('plugin.ai:knowledgeBase.docStatus.' + normalizeRunStatus(detailDoc.run).key)
                }}
                ({{ formatPercent(detailDoc.progress) }}%)
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item :label="t('plugin.ai:knowledgeBase.colSize')">
              <span class="kb-tabular">{{ formatBytes(detailDoc.size) }}</span>
            </el-descriptions-item>
            <el-descriptions-item :label="t('plugin.ai:knowledgeBase.colChunks')">
              <span class="kb-tabular">{{ formatCount(detailDoc.chunkCount) }}</span>
            </el-descriptions-item>
            <el-descriptions-item :label="t('plugin.ai:knowledgeBase.colTokens')">
              <span class="kb-tabular">{{ formatCount(detailDoc.tokenCount) }}</span>
            </el-descriptions-item>
            <el-descriptions-item :label="t('plugin.ai:knowledgeBase.fieldChunkMethod')">
              <span class="kb-mono">{{ detailDoc.chunkMethod || '—' }}</span>
            </el-descriptions-item>
            <el-descriptions-item :label="t('plugin.ai:knowledgeBase.processDuration')">
              <span class="kb-tabular">{{ formatDurationSeconds(detailDoc.processDuration) }}</span>
            </el-descriptions-item>
            <el-descriptions-item :label="t('plugin.ai:createdAt')">
              <span class="kb-tabular">{{ formatDateTime(detailDoc.createDate) }}</span>
            </el-descriptions-item>
            <el-descriptions-item :label="t('plugin.ai:knowledgeBase.colUpdatedAt')">
              <span class="kb-tabular">{{ formatDateTime(detailDoc.updateDate) }}</span>
            </el-descriptions-item>
            <el-descriptions-item
              v-if="kgraphStatusData"
              :label="t('plugin.ai:knowledgeGraph.extractionStatusLabel')"
              :span="2"
            >
              <div class="kb-kgraph-status-row">
                <el-tag
                  size="small"
                  :type="normalizeKgraphStatus(kgraphStatusData.kgraphStatus).tone"
                  effect="light"
                >
                  {{
                    t(
                      'plugin.ai:knowledgeGraph.status.' +
                        normalizeKgraphStatus(kgraphStatusData.kgraphStatus).key
                    )
                  }}
                </el-tag>
                <span
                  v-if="kgraphStatusData.updatedAt"
                  class="kb-tabular kb-kgraph-status-time"
                >
                  {{
                    t('plugin.ai:knowledgeGraph.extractionUpdatedAt', {
                      time: formatDateTime(kgraphStatusData.updatedAt),
                    })
                  }}
                </span>
                <span
                  v-if="kgraphStatusData.kgraphError"
                  class="kb-kgraph-status-err"
                >
                  {{ kgraphStatusData.kgraphError }}
                </span>
              </div>
            </el-descriptions-item>
          </el-descriptions>

          <div class="kb-detail-section">
            <h4 class="kb-detail-section__title">
              {{ t('plugin.ai:knowledgeBase.parseLogTitle') }}
            </h4>
            <pre class="kb-log-box">{{
              detailDoc.progressMsg?.trim() || t('plugin.ai:knowledgeBase.noParseLog')
            }}</pre>
          </div>

          <div
            v-if="detailDoc.parserConfig && Object.keys(detailDoc.parserConfig).length > 0"
            class="kb-detail-section"
          >
            <h4 class="kb-detail-section__title">
              {{ t('plugin.ai:knowledgeBase.parserConfigTitle') }}
            </h4>
            <pre class="kb-log-box">{{ JSON.stringify(detailDoc.parserConfig, null, 2) }}</pre>
          </div>
        </template>
      </div>
    </div>
  </el-drawer>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { CopyDocument, Refresh, Search } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useI18n } from '../../../i18n'
import { getDocument, getDocumentKgraphStatus, listDocumentChunks } from '../../../api/knowledge'
import {
  extractErrorMessage,
  formatBytes,
  formatCount,
  formatDateTime,
  formatDurationSeconds,
  formatPercent,
  normalizeRunStatus,
} from '../../../utils/knowledge/format'
import { normalizeKgraphStatus } from '../../../utils/knowledge/graph'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  datasetId: { type: String, default: '' },
  document: { type: Object, default: null },
  initialTab: { type: String, default: 'chunks' },
})

defineEmits(['update:modelValue'])
const { t } = useI18n()

const activeTab = ref('chunks')
const loadingChunks = ref(false)
const loadingDetail = ref(false)
const chunks = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const localFilter = ref('')
const detailDoc = ref(null)
const kgraphStatusData = ref(null)

const filteredChunks = computed(() => {
  const q = localFilter.value.trim().toLowerCase()
  if (!q) return chunks.value
  return chunks.value.filter((item) =>
    String(item.content || '')
      .toLowerCase()
      .includes(q)
  )
})

watch(
  () => [props.modelValue, props.document?.id, props.initialTab],
  ([open]) => {
    if (!open || !props.document?.id || !props.datasetId) return
    activeTab.value = props.initialTab || 'chunks'
    page.value = 1
    localFilter.value = ''
    detailDoc.value = props.document
    kgraphStatusData.value = null
    fetchChunks()
    fetchDetail()
    fetchKgraphStatus()
  }
)

async function fetchChunks() {
  if (!props.datasetId || !props.document?.id) return
  loadingChunks.value = true
  try {
    const res = await listDocumentChunks(props.datasetId, props.document.id, {
      page: page.value,
      pageSize: pageSize.value,
    })
    chunks.value = res?.rows || []
    total.value = Number(res?.total || 0)
    if (res?.doc) {
      detailDoc.value = res.doc
    }
  } catch (error) {
    ElMessage.error(extractErrorMessage(error, t('plugin.ai:knowledgeBase.loadChunksFailed')))
  } finally {
    loadingChunks.value = false
  }
}

async function fetchDetail() {
  if (!props.datasetId || !props.document?.id) return
  loadingDetail.value = true
  try {
    const res = await getDocument(props.datasetId, props.document.id)
    if (res?.data) {
      detailDoc.value = res.data
    }
  } catch {
    // keep list snapshot as fallback
  } finally {
    loadingDetail.value = false
  }
}

async function fetchKgraphStatus() {
  if (!props.datasetId || !props.document?.id) return
  try {
    const res = await getDocumentKgraphStatus(props.datasetId, props.document.id)
    if (res?.data) {
      kgraphStatusData.value = res.data
    }
  } catch {
    kgraphStatusData.value = null
  }
}

function handleSizeChange() {
  page.value = 1
  fetchChunks()
}

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text || '')
    ElMessage.success(t('plugin.ai:copied'))
  } catch {
    ElMessage.error(t('plugin.ai:copyFailed'))
  }
}
</script>

<style scoped>
.kb-drawer-body {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  background: var(--kb-canvas);
}

.kb-drawer-tabs {
  display: flex;
  gap: 6px;
  padding: 10px 20px 0;
  border-bottom: 1px solid var(--kb-border);
  background: var(--kb-surface);
}

.kb-drawer-tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 12px;
  border: none;
  border-bottom: 2px solid transparent;
  background: transparent;
  color: var(--kb-muted);
  font-size: 13.5px;
  font-weight: 500;
  cursor: pointer;
}

.kb-drawer-tab.is-active {
  color: var(--kb-accent);
  border-bottom-color: var(--kb-accent);
}

.kb-drawer-tab__badge {
  padding: 0 6px;
  border-radius: var(--kb-radius-pill);
  background: var(--kb-fill);
  font-size: 11px;
  color: var(--kb-muted);
}

.kb-drawer-pane {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  padding: 16px 20px;
  gap: 12px;
}

.kb-detail-pane {
  overflow-y: auto;
}

.kb-chunks-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.kb-chunks-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.kb-chunks-skeleton {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.kb-chunk-skel {
  height: 108px;
  border-radius: var(--kb-radius-sm);
  background: var(--kb-fill);
}

.kb-chunks-empty {
  padding: 48px 16px;
  text-align: center;
  color: var(--kb-muted);
}

.kb-chunks-empty__title {
  margin: 0 0 6px;
  font-size: 14px;
  font-weight: 600;
  color: var(--kb-text);
}

.kb-chunks-empty__desc {
  margin: 0;
  font-size: 12.5px;
}

.kb-chunk-card {
  border: 1px solid var(--kb-border);
  border-radius: var(--kb-radius-sm);
  background: var(--kb-surface);
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.kb-chunk-card__head {
  display: flex;
  align-items: center;
  gap: 8px;
}

.kb-chunk-index {
  font-size: 12px;
  font-weight: 600;
  color: var(--kb-accent);
}

.kb-chunk-id {
  flex: 1;
  min-width: 0;
  font-family: var(--kb-mono);
  font-size: 11.5px;
  color: var(--kb-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kb-chunk-card__content {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: inherit;
  font-size: 13px;
  line-height: 1.65;
  color: var(--kb-text);
  max-width: 72ch;
}

.kb-chunk-card__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.kb-chunks-pager {
  display: flex;
  justify-content: flex-end;
  padding-top: 4px;
  border-top: 1px solid var(--kb-border);
}

.kb-detail-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.kb-detail-section__title {
  margin: 4px 0 0;
  font-size: 13px;
  font-weight: 600;
  color: var(--kb-text);
}

.kb-log-box {
  margin: 0;
  padding: 12px 14px;
  border-radius: var(--kb-radius-sm);
  border: 1px solid var(--kb-border);
  background: var(--kb-code-bg);
  font-family: var(--kb-mono);
  font-size: 12px;
  line-height: 1.55;
  white-space: pre-wrap;
  word-break: break-word;
  color: var(--kb-ink-secondary);
  max-height: 280px;
  overflow: auto;
}

.kb-mono {
  font-family: var(--kb-mono);
  font-size: 12px;
}

.kb-kgraph-status-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.kb-kgraph-status-time {
  font-size: 12px;
  color: var(--kb-muted);
}

.kb-kgraph-status-err {
  font-size: 12px;
  color: var(--kb-danger);
  word-break: break-word;
}
</style>
