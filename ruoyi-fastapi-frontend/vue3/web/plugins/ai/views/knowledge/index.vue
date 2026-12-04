<template>
  <div
    ref="rootRef"
    class="kb-page kb-workbench-theme"
    :style="workbenchStyle"
  >
    <DatasetRail
      v-if="!isCompact"
      :datasets="datasets"
      :active-id="activeDatasetId"
      :loading="loadingDatasets"
      :syncing="syncing"
      :is-admin="isAdmin"
      :health-online="health.online"
      :health-message="health.message"
      :search-query="searchQuery"
      :scope="scope"
      :stats="stats"
      :selected-ids="selectedDatasetIds"
      @update:search-query="handleSearchQueryChange"
      @update:scope="handleScopeChange"
      @select="handleSelectDataset"
      @create="createDialogOpen = true"
      @sync="handleSyncDatasets"
      @toggle-select="handleToggleSelectDataset"
      @clear-selection="selectedDatasetIds = []"
      @batch-delete="handleDeleteDatasets"
    />

    <main class="kb-main">
      <div
        v-if="pageError"
        class="kb-error-banner"
        role="alert"
      >
        <div class="kb-error-banner__content">
          <el-icon><WarningFilled /></el-icon>
          <span>{{ pageError }}</span>
        </div>
        <div class="kb-error-banner__actions">
          <el-button
            size="small"
            text
            @click="refreshAll"
          >
            {{ t('plugin.ai:knowledgeBase.retry') }}
          </el-button>
          <el-button
            size="small"
            text
            @click="pageError = ''"
          >
            <el-icon><Close /></el-icon>
          </el-button>
        </div>
      </div>

      <template v-if="activeDataset">
        <header class="kb-main__header">
          <div class="kb-main__heading-row">
            <div class="kb-main__title-block">
              <el-button
                v-if="isCompact"
                size="small"
                text
                circle
                class="kb-main__rail-toggle"
                :aria-label="t('plugin.ai:knowledgeBase.openCatalog')"
                @click="mobileRailOpen = true"
              >
                <el-icon><Expand /></el-icon>
              </el-button>

              <div class="kb-main__title-text">
                <div class="kb-main__name-line">
                  <h1 class="kb-main__title">{{ activeDataset.name }}</h1>

                  <span
                    class="kb-header-pill"
                    :class="activeDataset.visibility === 'public' ? 'is-public' : 'is-private'"
                  >
                    <el-icon :size="12">
                      <Unlock v-if="activeDataset.visibility === 'public'" />
                      <Lock v-else />
                    </el-icon>
                    <span>
                      {{
                        activeDataset.visibility === 'public'
                          ? t('plugin.ai:knowledgeBase.visibilityPublic')
                          : t('plugin.ai:knowledgeBase.visibilityPrivate')
                      }}
                    </span>
                  </span>

                  <span
                    v-if="!activeDataset.canManage"
                    class="kb-header-pill is-readonly"
                  >
                    <el-icon :size="12"><View /></el-icon>
                    <span>{{ t('plugin.ai:knowledgeBase.readOnlyBadge') }}</span>
                  </span>
                </div>

                <p
                  v-if="activeDataset.description"
                  class="kb-main__desc"
                >
                  {{ activeDataset.description }}
                </p>
              </div>
            </div>

            <div class="kb-main__header-actions">
              <el-button
                size="small"
                @click="openDatasetGraph"
              >
                <el-icon><Share /></el-icon>
                <span>{{ t('plugin.ai:knowledgeGraph.title') }}</span>
              </el-button>
              <el-button
                v-if="activeDataset.canManage"
                size="small"
                @click="activeTab = 'settings'"
              >
                <el-icon><Setting /></el-icon>
                <span>{{ t('plugin.ai:knowledgeBase.tabSettings') }}</span>
              </el-button>
              <el-button
                size="small"
                text
                :loading="loadingDatasets || loadingDocs"
                @click="refreshActive"
              >
                <el-icon><Refresh /></el-icon>
              </el-button>
            </div>
          </div>

          <div class="kb-main__meta-strip kb-tabular">
            <span class="kb-meta-item">
              <span class="kb-meta-item__label">{{ t('plugin.ai:knowledgeBase.creator') }}</span>
              <span class="kb-meta-item__value">
                {{ activeDataset.ownerUserName }}
                <template v-if="activeDataset.ownerIsAdmin">
                  ({{ t('plugin.ai:knowledgeBase.roleAdmin') }})
                </template>
              </span>
            </span>

            <span class="kb-meta-sep" />

            <span class="kb-meta-item">
              <span class="kb-meta-item__label">{{
                t('plugin.ai:knowledgeBase.fieldEmbeddingModel')
              }}</span>
              <span class="kb-meta-item__value kb-mono">{{
                activeDataset.embeddingModel || '—'
              }}</span>
            </span>

            <span class="kb-meta-sep" />

            <span class="kb-meta-item">
              <span class="kb-meta-item__label">{{
                t('plugin.ai:knowledgeBase.fieldChunkMethod')
              }}</span>
              <span class="kb-meta-item__value">{{ activeDataset.chunkMethod || 'naive' }}</span>
            </span>

            <span class="kb-meta-sep" />

            <span class="kb-meta-item">
              <span class="kb-meta-item__label">{{ t('plugin.ai:knowledgeBase.colDocs') }}</span>
              <span class="kb-meta-item__value">{{
                formatCount(activeDataset.documentCount)
              }}</span>
            </span>

            <span class="kb-meta-sep" />

            <span class="kb-meta-item">
              <span class="kb-meta-item__label">{{ t('plugin.ai:knowledgeBase.colChunks') }}</span>
              <span class="kb-meta-item__value">{{ formatCount(activeDataset.chunkCount) }}</span>
            </span>

            <span class="kb-meta-sep" />

            <span class="kb-meta-item">
              <span class="kb-meta-item__label">{{ t('plugin.ai:knowledgeBase.colTokens') }}</span>
              <span class="kb-meta-item__value">{{ formatCount(activeDataset.tokenNum) }}</span>
            </span>
          </div>

          <nav
            class="kb-main__tabs"
            role="tablist"
          >
            <button
              type="button"
              role="tab"
              class="kb-main-tab"
              :class="{ 'is-active': activeTab === 'documents' }"
              :aria-selected="activeTab === 'documents'"
              @click="activeTab = 'documents'"
            >
              <el-icon :size="15"><Document /></el-icon>
              <span>{{ t('plugin.ai:knowledgeBase.tabDocuments') }}</span>
              <span class="kb-main-tab__badge kb-tabular">{{ docsTotal }}</span>
            </button>

            <button
              type="button"
              role="tab"
              class="kb-main-tab"
              :class="{ 'is-active': activeTab === 'retrieval' }"
              :aria-selected="activeTab === 'retrieval'"
              @click="activeTab = 'retrieval'"
            >
              <el-icon :size="15"><Search /></el-icon>
              <span>{{ t('plugin.ai:knowledgeBase.tabRetrieval') }}</span>
            </button>

            <button
              type="button"
              role="tab"
              class="kb-main-tab"
              :class="{ 'is-active': activeTab === 'settings' }"
              :aria-selected="activeTab === 'settings'"
              @click="activeTab = 'settings'"
            >
              <el-icon :size="15"><Setting /></el-icon>
              <span>{{ t('plugin.ai:knowledgeBase.tabSettings') }}</span>
            </button>
          </nav>
        </header>

        <section class="kb-main__body">
          <DocumentPanel
            v-if="activeTab === 'documents'"
            :dataset="activeDataset"
            :documents="documents"
            :total="docsTotal"
            :page="docsPage"
            :page-size="docsPageSize"
            :loading="loadingDocs"
            :keywords="docKeywords"
            :status-filter="docStatusFilter"
            @update:keywords="docKeywords = $event"
            @update:status-filter="docStatusFilter = $event"
            @update:page="handleDocsPageChange"
            @update:page-size="handleDocsPageSizeChange"
            @search="handleSearchDocs"
            @refresh="refreshActive"
            @open-upload="uploadDialogOpen = true"
            @parse="handleStartParse"
            @stop-parse="handleStopParse"
            @rechunk="openRechunkDialog"
            @delete="handleDeleteDocuments"
            @inspect-chunks="(doc) => openDocDrawer(doc, 'chunks')"
            @inspect-graph="openDocGraph"
            @inspect-detail="(doc) => openDocDrawer(doc, 'detail')"
          />

          <RetrievalPanel
            v-else-if="activeTab === 'retrieval'"
            :dataset="activeDataset"
            :all-datasets="allVisibleDatasets"
          />

          <DatasetSettingsPanel
            v-else
            :dataset="activeDataset"
            :saving="savingSettings"
            :embedding-models="embeddingModels"
            :embedding-models-loading="loadingEmbeddingModels"
            @save="handleSaveSettings"
            @delete="(ds) => handleDeleteDatasets([ds.id])"
            @refresh-embedding-models="fetchEmbeddingModels"
          />
        </section>
      </template>

      <div
        v-else
        class="kb-main__empty-stage"
      >
        <div
          v-if="isCompact"
          class="kb-main__compact-top"
        >
          <el-button
            size="small"
            @click="mobileRailOpen = true"
          >
            <el-icon><Expand /></el-icon>
            <span>{{ t('plugin.ai:knowledgeBase.openCatalog') }}</span>
          </el-button>
        </div>

        <div class="kb-empty-stage__card">
          <el-icon
            class="kb-empty-stage__icon"
            :size="36"
          >
            <Collection />
          </el-icon>
          <h2 class="kb-empty-stage__title">{{ t('plugin.ai:knowledgeBase.stageEmptyTitle') }}</h2>
          <p class="kb-empty-stage__desc">{{ t('plugin.ai:knowledgeBase.stageEmptyDesc') }}</p>

          <ol class="kb-pipeline-steps">
            <li>{{ t('plugin.ai:knowledgeBase.pipelineStep1') }}</li>
            <li>{{ t('plugin.ai:knowledgeBase.pipelineStep2') }}</li>
            <li>{{ t('plugin.ai:knowledgeBase.pipelineStep3') }}</li>
            <li>{{ t('plugin.ai:knowledgeBase.pipelineStep4') }}</li>
          </ol>

          <div class="kb-empty-stage__actions">
            <el-button
              type="primary"
              @click="createDialogOpen = true"
            >
              <el-icon><Plus /></el-icon>
              <span>{{ t('plugin.ai:knowledgeBase.create') }}</span>
            </el-button>
            <el-button
              v-if="isAdmin"
              :loading="syncing"
              @click="handleSyncDatasets"
            >
              <el-icon><Refresh /></el-icon>
              <span>{{ t('plugin.ai:knowledgeBase.syncRagflow') }}</span>
            </el-button>
          </div>
        </div>
      </div>
    </main>

    <!-- Mobile Rail Drawer -->
    <el-drawer
      v-if="isCompact"
      v-model="mobileRailOpen"
      direction="ltr"
      :with-header="false"
      size="320px"
      class="kb-drawer"
    >
      <DatasetRail
        style="width: 100%"
        :datasets="datasets"
        :active-id="activeDatasetId"
        :loading="loadingDatasets"
        :syncing="syncing"
        :is-admin="isAdmin"
        :health-online="health.online"
        :health-message="health.message"
        :search-query="searchQuery"
        :scope="scope"
        :stats="stats"
        :selected-ids="selectedDatasetIds"
        @update:search-query="handleSearchQueryChange"
        @update:scope="handleScopeChange"
        @select="handleSelectDatasetMobile"
        @create="
          () => {
            mobileRailOpen = false
            createDialogOpen = true
          }
        "
        @sync="handleSyncDatasets"
        @toggle-select="handleToggleSelectDataset"
        @clear-selection="selectedDatasetIds = []"
        @batch-delete="handleDeleteDatasets"
      />
    </el-drawer>

    <DatasetFormDialog
      v-model="createDialogOpen"
      :submitting="creatingDataset"
      :is-admin="isAdmin"
      :embedding-models="embeddingModels"
      :embedding-models-loading="loadingEmbeddingModels"
      @submit="handleCreateDataset"
      @refresh-embedding-models="fetchEmbeddingModels"
    />

    <DocumentUploadDialog
      v-model="uploadDialogOpen"
      :dataset-id="activeDataset?.id || ''"
      :dataset-name="activeDataset?.name || ''"
      @uploaded="handleDocumentsUploaded"
    />

    <DocumentChunksDrawer
      v-model="chunksDrawerOpen"
      :dataset-id="activeDataset?.id || ''"
      :document="inspectedDocument"
      :initial-tab="chunksDrawerTab"
    />

    <DocumentGraphDialog
      v-model="graphDialogOpen"
      :dataset-id="activeDataset?.id || ''"
      :document="graphDocument"
    />

    <DocumentRechunkDialog
      v-model="rechunkDialogOpen"
      :document="rechunkDocument"
      :dataset-chunk-method="activeDataset?.chunkMethod || 'naive'"
      :submitting="rechunkSubmitting"
      @submit="handleRechunkDocument"
    />
  </div>
</template>

<script setup>
import { computed, onActivated, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  Close,
  Collection,
  Document,
  Expand,
  Lock,
  Plus,
  Refresh,
  Search,
  Setting,
  Share,
  Unlock,
  View,
  WarningFilled,
} from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import useUserStore from '@/store/modules/user'
import { useI18n } from '../../i18n'
import {
  createDataset,
  deleteDatasets,
  deleteDocuments,
  getDataset,
  getKnowledgeHealth,
  listDatasets,
  listDocuments,
  listEmbeddingModels,
  startParseDocuments,
  stopParseDocuments,
  syncDatasets,
  updateDataset,
  updateDocumentChunkMethod,
} from '../../api/knowledge'
import { extractErrorMessage, formatCount, normalizeRunStatus } from '../../utils/knowledge/format'
import DatasetRail from './components/DatasetRail.vue'
import DatasetFormDialog from './components/DatasetFormDialog.vue'
import DocumentPanel from './components/DocumentPanel.vue'
import DocumentUploadDialog from './components/DocumentUploadDialog.vue'
import DocumentChunksDrawer from './components/DocumentChunksDrawer.vue'
import DocumentGraphDialog from './components/DocumentGraphDialog.vue'
import DocumentRechunkDialog from './components/DocumentRechunkDialog.vue'
import RetrievalPanel from './components/RetrievalPanel.vue'
import DatasetSettingsPanel from './components/DatasetSettingsPanel.vue'
import './theme.css'

defineOptions({ name: 'KnowledgeBase' })

const { t } = useI18n()
const router = useRouter()
const userStore = useUserStore()

const rootRef = ref(null)
const topOffset = ref(84)
const viewportWidth = ref(typeof window !== 'undefined' ? window.innerWidth : 1280)
const isCompact = computed(() => viewportWidth.value < 960)
const mobileRailOpen = ref(false)

const workbenchStyle = computed(() => ({
  height: `calc(100dvh - ${topOffset.value}px)`,
}))

// Role & health state
const serverIsAdmin = ref(null)
const isAdmin = computed(() => {
  if (serverIsAdmin.value !== null) return serverIsAdmin.value
  const roles = userStore.roles || []
  const perms = userStore.permissions || []
  return Number(userStore.id) === 1 || roles.includes('admin') || perms.includes('*:*:*')
})

const health = reactive({
  online: true,
  configured: true,
  message: '',
})
const pageError = ref('')

// Managed embedding models from AI Model Management
const embeddingModels = ref([])
const loadingEmbeddingModels = ref(false)

// Dataset catalog state
const datasets = ref([])
const allVisibleDatasets = ref([])
const stats = ref({ all: 0, mine: 0, public: 0, private: 0 })
const loadingDatasets = ref(false)
const syncing = ref(false)
const searchQuery = ref('')
const scope = ref('all')
const activeDatasetId = ref('')
const activeDatasetDetail = ref(null)
const selectedDatasetIds = ref([])
const activeTab = ref('documents')

// Documents state
const documents = ref([])
const docsTotal = ref(0)
const docsPage = ref(1)
const docsPageSize = ref(20)
const docKeywords = ref('')
const docStatusFilter = ref('')
const loadingDocs = ref(false)

// Dialog / drawer states
const createDialogOpen = ref(false)
const creatingDataset = ref(false)
const uploadDialogOpen = ref(false)
const savingSettings = ref(false)
const chunksDrawerOpen = ref(false)
const chunksDrawerTab = ref('chunks')
const inspectedDocument = ref(null)
const graphDialogOpen = ref(false)
const graphDocument = ref(null)
const rechunkDialogOpen = ref(false)
const rechunkDocument = ref(null)
const rechunkSubmitting = ref(false)

let searchDebounceTimer = null
let pollTimer = null

const activeDataset = computed(() => {
  if (activeDatasetDetail.value && activeDatasetDetail.value.id === activeDatasetId.value) {
    return activeDatasetDetail.value
  }
  return (
    datasets.value.find((item) => item.id === activeDatasetId.value) ||
    allVisibleDatasets.value.find((item) => item.id === activeDatasetId.value) ||
    null
  )
})

function measureLayout() {
  if (typeof window === 'undefined') return
  viewportWidth.value = window.innerWidth
  if (rootRef.value) {
    const rect = rootRef.value.getBoundingClientRect()
    if (rect.top >= 0 && rect.top < 240) {
      topOffset.value = Math.round(rect.top)
    }
  }
}

async function fetchEmbeddingModels() {
  loadingEmbeddingModels.value = true
  try {
    const res = await listEmbeddingModels()
    embeddingModels.value = res?.rows || []
  } catch {
    // keep previously loaded list on transient error
  } finally {
    loadingEmbeddingModels.value = false
  }
}

async function fetchHealth() {
  try {
    const res = await getKnowledgeHealth()
    const d = res?.data || {}
    health.online = Boolean(d.online)
    health.configured = d.configured !== false
    health.message = d.message || ''
    if (!health.online && d.message) {
      pageError.value = d.message
    }
  } catch (error) {
    health.online = false
    health.message = extractErrorMessage(error, t('plugin.ai:knowledgeBase.serviceOfflineTip'))
  }
}

async function fetchDatasets({ preserveSelection = true } = {}) {
  loadingDatasets.value = true
  try {
    const res = await listDatasets({
      page: 1,
      pageSize: 100,
      name: searchQuery.value.trim() || undefined,
      scope: scope.value,
    })
    const rows = res?.rows || []
    datasets.value = rows
    if (res?.stats) {
      stats.value = res.stats
    }
    if (typeof res?.isAdmin === 'boolean') {
      serverIsAdmin.value = res.isAdmin
    }
    if (scope.value === 'all' && !searchQuery.value.trim()) {
      allVisibleDatasets.value = rows
    } else if (allVisibleDatasets.value.length === 0) {
      allVisibleDatasets.value = rows
    }
    pageError.value = ''
    health.online = true

    const validIds = new Set(rows.map((r) => r.id))
    selectedDatasetIds.value = selectedDatasetIds.value.filter((id) => validIds.has(id))

    if (!preserveSelection || !activeDatasetId.value || !validIds.has(activeDatasetId.value)) {
      if (rows.length > 0) {
        activeDatasetId.value = rows[0].id
        activeDatasetDetail.value = rows[0]
      } else {
        activeDatasetId.value = ''
        activeDatasetDetail.value = null
        documents.value = []
        docsTotal.value = 0
      }
    } else {
      const updated = rows.find((r) => r.id === activeDatasetId.value)
      if (updated) {
        activeDatasetDetail.value = updated
      }
    }
  } catch (error) {
    pageError.value = extractErrorMessage(error, t('plugin.ai:knowledgeBase.loadDatasetsFailed'))
  } finally {
    loadingDatasets.value = false
  }
}

async function fetchActiveDatasetDetail(datasetId) {
  if (!datasetId) return
  try {
    const res = await getDataset(datasetId)
    if (res?.data && activeDatasetId.value === datasetId) {
      activeDatasetDetail.value = res.data
    }
  } catch {
    // keep cached catalog record
  }
}

async function fetchDocuments({ silent = false } = {}) {
  const datasetId = activeDatasetId.value
  if (!datasetId) return
  const prevRunningIds = new Set(
    documents.value.filter((doc) => normalizeRunStatus(doc.run).isRunning).map((doc) => doc.id)
  )
  if (!silent) {
    loadingDocs.value = true
  }
  try {
    const res = await listDocuments(datasetId, {
      page: docsPage.value,
      pageSize: docsPageSize.value,
      keywords: docKeywords.value.trim() || undefined,
      status: docStatusFilter.value || undefined,
    })
    if (activeDatasetId.value !== datasetId) return
    const nextRows = res?.rows || []
    documents.value = nextRows
    docsTotal.value = Number(res?.total || 0)
    schedulePollingIfNeeded()
    const finishedAny =
      prevRunningIds.size > 0 &&
      nextRows.some((doc) => prevRunningIds.has(doc.id) && !normalizeRunStatus(doc.run).isRunning)
    if (finishedAny) {
      fetchActiveDatasetDetail(datasetId)
      fetchDatasets({ preserveSelection: true })
    }
  } catch (error) {
    if (!silent) {
      ElMessage.error(extractErrorMessage(error, t('plugin.ai:knowledgeBase.loadDocsFailed')))
    }
  } finally {
    if (!silent) {
      loadingDocs.value = false
    }
  }
}

function stopPolling() {
  if (pollTimer) {
    clearTimeout(pollTimer)
    pollTimer = null
  }
}

function schedulePollingIfNeeded() {
  stopPolling()
  const hasRunning = documents.value.some((doc) => normalizeRunStatus(doc.run).isRunning)
  if (hasRunning && activeDatasetId.value) {
    pollTimer = setTimeout(async () => {
      await fetchDocuments({ silent: true })
    }, 1500)
  }
}

watch(activeDatasetId, (newId) => {
  stopPolling()
  docsPage.value = 1
  docKeywords.value = ''
  docStatusFilter.value = ''
  documents.value = []
  docsTotal.value = 0
  if (newId) {
    fetchActiveDatasetDetail(newId)
    fetchDocuments()
  }
})

function handleSearchQueryChange(val) {
  searchQuery.value = val
  if (searchDebounceTimer) clearTimeout(searchDebounceTimer)
  searchDebounceTimer = setTimeout(() => {
    fetchDatasets({ preserveSelection: true })
  }, 260)
}

function handleScopeChange(nextScope) {
  scope.value = nextScope
  fetchDatasets({ preserveSelection: true })
}

function handleSelectDataset(item) {
  activeDatasetId.value = item.id
  activeDatasetDetail.value = item
}

function handleSelectDatasetMobile(item) {
  handleSelectDataset(item)
  mobileRailOpen.value = false
}

function handleToggleSelectDataset(id, checked) {
  if (checked) {
    if (!selectedDatasetIds.value.includes(id)) {
      selectedDatasetIds.value = [...selectedDatasetIds.value, id]
    }
  } else {
    selectedDatasetIds.value = selectedDatasetIds.value.filter((item) => item !== id)
  }
}

async function handleCreateDataset(payload) {
  creatingDataset.value = true
  try {
    const res = await createDataset(payload)
    const created = res?.data
    createDialogOpen.value = false
    ElMessage.success(t('plugin.ai:knowledgeBase.createSuccess'))
    scope.value = 'all'
    searchQuery.value = ''
    await fetchDatasets({ preserveSelection: false })
    if (created?.id) {
      activeDatasetId.value = created.id
      activeDatasetDetail.value = created
      activeTab.value = 'documents'
    }
  } catch (error) {
    ElMessage.error(extractErrorMessage(error, t('plugin.ai:knowledgeBase.createFailed')))
  } finally {
    creatingDataset.value = false
  }
}

async function handleSaveSettings(payload) {
  if (!activeDataset.value?.id) return
  savingSettings.value = true
  try {
    const res = await updateDataset(activeDataset.value.id, payload)
    if (res?.data) {
      activeDatasetDetail.value = res.data
    }
    ElMessage.success(t('plugin.ai:updated'))
    await fetchDatasets({ preserveSelection: true })
  } catch (error) {
    ElMessage.error(extractErrorMessage(error, t('plugin.ai:knowledgeBase.updateFailed')))
  } finally {
    savingSettings.value = false
  }
}

async function handleDeleteDatasets(ids) {
  const cleanIds = (ids || []).filter(Boolean)
  if (cleanIds.length === 0) return
  const targetNames = cleanIds
    .map((id) => datasets.value.find((d) => d.id === id)?.name || id)
    .slice(0, 3)
    .join('、')
  const suffix =
    cleanIds.length > 3
      ? t('plugin.ai:knowledgeBase.deleteMoreSuffix', { count: cleanIds.length })
      : ''

  try {
    await ElMessageBox.confirm(
      t('plugin.ai:knowledgeBase.deleteDatasetConfirm', { name: targetNames + suffix }),
      t('plugin.ai:knowledgeBase.deleteDatasetTitle'),
      {
        type: 'warning',
        confirmButtonText: t('plugin.ai:delete'),
        cancelButtonText: t('plugin.ai:cancel'),
      }
    )
  } catch {
    return
  }

  try {
    await deleteDatasets(cleanIds)
    ElMessage.success(t('plugin.ai:deletedSuccessfully'))
    selectedDatasetIds.value = selectedDatasetIds.value.filter((id) => !cleanIds.includes(id))
    if (cleanIds.includes(activeDatasetId.value)) {
      activeDatasetId.value = ''
      activeDatasetDetail.value = null
    }
    await fetchDatasets({ preserveSelection: true })
  } catch (error) {
    ElMessage.error(extractErrorMessage(error, t('plugin.ai:knowledgeBase.deleteFailed')))
  }
}

async function handleSyncDatasets() {
  syncing.value = true
  try {
    const res = await syncDatasets()
    const total = res?.data?.syncedTotal ?? 0
    ElMessage.success(t('plugin.ai:knowledgeBase.syncSuccess', { count: total }))
    await fetchDatasets({ preserveSelection: true })
  } catch (error) {
    ElMessage.error(extractErrorMessage(error, t('plugin.ai:knowledgeBase.syncFailed')))
  } finally {
    syncing.value = false
  }
}

function handleSearchDocs() {
  docsPage.value = 1
  fetchDocuments()
}

function handleDocsPageChange(nextPage) {
  docsPage.value = nextPage
  fetchDocuments()
}

function handleDocsPageSizeChange(nextSize) {
  docsPageSize.value = nextSize
  docsPage.value = 1
  fetchDocuments()
}

async function handleDocumentsUploaded() {
  docsPage.value = 1
  await Promise.all([fetchDocuments(), fetchDatasets({ preserveSelection: true })])
}

async function handleStartParse(documentIds) {
  if (!activeDataset.value?.id || !documentIds?.length) return
  try {
    await startParseDocuments(activeDataset.value.id, documentIds)
    ElMessage.success(t('plugin.ai:knowledgeBase.parseStarted'))
    await fetchDocuments()
  } catch (error) {
    ElMessage.error(extractErrorMessage(error, t('plugin.ai:knowledgeBase.parseStartFailed')))
  }
}

async function handleStopParse(documentIds) {
  if (!activeDataset.value?.id || !documentIds?.length) return
  try {
    await stopParseDocuments(activeDataset.value.id, documentIds)
    ElMessage.success(t('plugin.ai:knowledgeBase.parseStopped'))
    await fetchDocuments()
  } catch (error) {
    ElMessage.error(extractErrorMessage(error, t('plugin.ai:knowledgeBase.parseStopFailed')))
  }
}

async function handleDeleteDocuments(documentIds) {
  if (!activeDataset.value?.id || !documentIds?.length) return
  try {
    await ElMessageBox.confirm(
      t('plugin.ai:knowledgeBase.deleteDocsConfirm', { count: documentIds.length }),
      t('plugin.ai:knowledgeBase.deleteDocsTitle'),
      {
        type: 'warning',
        confirmButtonText: t('plugin.ai:delete'),
        cancelButtonText: t('plugin.ai:cancel'),
      }
    )
  } catch {
    return
  }

  try {
    await deleteDocuments(activeDataset.value.id, documentIds)
    ElMessage.success(t('plugin.ai:deletedSuccessfully'))
    await Promise.all([fetchDocuments(), fetchDatasets({ preserveSelection: true })])
  } catch (error) {
    ElMessage.error(extractErrorMessage(error, t('plugin.ai:knowledgeBase.deleteFailed')))
  }
}

function openDocDrawer(doc, tab) {
  inspectedDocument.value = doc
  chunksDrawerTab.value = tab
  chunksDrawerOpen.value = true
}

function openDocGraph(doc) {
  graphDocument.value = doc
  graphDialogOpen.value = true
}

function openRechunkDialog(doc) {
  rechunkDocument.value = doc
  rechunkDialogOpen.value = true
}

async function handleRechunkDocument({ chunkMethod, autoParse }) {
  const datasetId = activeDataset.value?.id
  const docId = rechunkDocument.value?.id
  if (!datasetId || !docId) return
  rechunkSubmitting.value = true
  try {
    const res = await updateDocumentChunkMethod(datasetId, docId, {
      chunkMethod,
      autoParse,
    })
    rechunkDialogOpen.value = false
    const serverMsg = typeof res?.msg === 'string' ? res.msg.trim() : ''
    const fallbackMsg = autoParse
      ? t('plugin.ai:knowledgeBase.rechunkSuccessAutoParse')
      : t('plugin.ai:knowledgeBase.rechunkSuccess')
    ElMessage.success(serverMsg && serverMsg !== '操作成功' ? serverMsg : fallbackMsg)
    await Promise.all([
      fetchDocuments(),
      fetchActiveDatasetDetail(datasetId),
      fetchDatasets({ preserveSelection: true }),
    ])
    if (autoParse && !pollTimer && activeDatasetId.value === datasetId) {
      pollTimer = setTimeout(async () => {
        await fetchDocuments({ silent: true })
        await fetchActiveDatasetDetail(datasetId)
      }, 1200)
    }
  } catch (error) {
    ElMessage.error(extractErrorMessage(error, t('plugin.ai:knowledgeBase.rechunkFailed')))
  } finally {
    rechunkSubmitting.value = false
  }
}

function openDatasetGraph() {
  if (!activeDataset.value?.id) return
  router.push({
    path: '/knowledge/graph',
    query: { datasetId: activeDataset.value.id },
  })
}

async function refreshActive() {
  if (!activeDatasetId.value) return
  await Promise.all([
    fetchActiveDatasetDetail(activeDatasetId.value),
    fetchDocuments(),
    fetchDatasets({ preserveSelection: true }),
  ])
}

async function refreshAll() {
  await Promise.all([
    fetchHealth(),
    fetchEmbeddingModels(),
    fetchDatasets({ preserveSelection: true }),
  ])
}

onMounted(async () => {
  measureLayout()
  window.addEventListener('resize', measureLayout)
  await refreshAll()
})

onActivated(() => {
  fetchEmbeddingModels()
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', measureLayout)
  if (searchDebounceTimer) clearTimeout(searchDebounceTimer)
  stopPolling()
})
</script>

<style scoped>
.kb-page {
  display: flex;
  width: 100%;
  min-height: 540px;
  background: var(--kb-canvas);
  overflow: hidden;
}

.kb-main {
  flex: 1;
  min-width: 0;
  height: 100%;
  display: flex;
  flex-direction: column;
  background: var(--kb-canvas);
}

.kb-error-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 9px 18px;
  background: var(--kb-danger-soft);
  border-bottom: 1px solid color-mix(in srgb, var(--kb-danger) 30%, var(--kb-border));
  color: var(--kb-danger);
  font-size: 13px;
}

.kb-error-banner__content {
  display: flex;
  align-items: center;
  gap: 8px;
}

.kb-error-banner__actions {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}

.kb-main__header {
  padding: 16px 24px 0;
  border-bottom: 1px solid var(--kb-border);
  background: var(--kb-surface);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.kb-main__heading-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

.kb-main__title-block {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  min-width: 0;
}

.kb-main__title-text {
  min-width: 0;
}

.kb-main__name-line {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.kb-main__title {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
  color: var(--kb-text);
  letter-spacing: -0.02em;
}

.kb-header-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  border-radius: var(--kb-radius-pill);
  font-size: 11.5px;
  font-weight: 500;
}

.kb-header-pill.is-public {
  background: var(--kb-success-soft);
  color: var(--kb-success);
}

.kb-header-pill.is-private {
  background: var(--kb-fill);
  color: var(--kb-muted);
}

.kb-header-pill.is-readonly {
  background: var(--kb-warning-soft);
  color: var(--kb-warning);
}

.kb-main__desc {
  margin: 4px 0 0;
  font-size: 13px;
  color: var(--kb-muted);
  max-width: 72ch;
}

.kb-main__header-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.kb-main__meta-strip {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px 12px;
  font-size: 12px;
}

.kb-meta-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.kb-meta-item__label {
  color: var(--kb-muted);
}

.kb-meta-item__value {
  color: var(--kb-ink-secondary);
  font-weight: 500;
}

.kb-meta-sep {
  width: 1px;
  height: 11px;
  background: var(--kb-border-strong);
}

.kb-mono {
  font-family: var(--kb-mono);
  font-size: 11.5px;
}

.kb-main__tabs {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-top: 2px;
}

.kb-main-tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 9px 14px;
  border: none;
  border-bottom: 2px solid transparent;
  background: transparent;
  color: var(--kb-muted);
  font-size: 13.5px;
  font-weight: 500;
  cursor: pointer;
  transition:
    color 140ms var(--kb-ease),
    border-color 140ms var(--kb-ease);
}

.kb-main-tab:hover {
  color: var(--kb-text);
}

.kb-main-tab.is-active {
  color: var(--kb-accent);
  border-bottom-color: var(--kb-accent);
  font-weight: 600;
}

.kb-main-tab__badge {
  padding: 0 6px;
  border-radius: var(--kb-radius-pill);
  background: var(--kb-fill);
  color: var(--kb-muted);
  font-size: 11px;
}

.kb-main-tab.is-active .kb-main-tab__badge {
  background: var(--kb-accent-soft);
  color: var(--kb-accent);
}

.kb-main__body {
  flex: 1;
  min-height: 0;
  padding: 16px 24px 18px;
  display: flex;
  flex-direction: column;
}

.kb-main__empty-stage {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 24px;
}

.kb-main__compact-top {
  align-self: flex-start;
  margin-bottom: 16px;
}

.kb-empty-stage__card {
  max-width: 480px;
  width: 100%;
  padding: 28px 30px;
  border-radius: var(--kb-radius-lg);
  border: 1px solid var(--kb-border);
  background: var(--kb-surface);
  text-align: center;
}

.kb-empty-stage__icon {
  color: var(--kb-accent);
  margin-bottom: 12px;
}

.kb-empty-stage__title {
  margin: 0 0 8px;
  font-size: 16px;
  font-weight: 600;
  color: var(--kb-text);
}

.kb-empty-stage__desc {
  margin: 0 0 18px;
  font-size: 13px;
  color: var(--kb-muted);
  line-height: 1.55;
}

.kb-pipeline-steps {
  margin: 0 0 20px;
  padding: 12px 16px 12px 30px;
  border-radius: var(--kb-radius-sm);
  background: var(--kb-fill-subtle);
  border: 1px solid var(--kb-border);
  text-align: left;
  font-size: 12.5px;
  color: var(--kb-ink-secondary);
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.kb-empty-stage__actions {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
}

@media (max-width: 767px) {
  .kb-main__header {
    padding: 12px 14px 0;
  }

  .kb-main__body {
    padding: 12px 14px 14px;
  }
}
</style>
