<template>
  <div
    ref="rootRef"
    class="kg-page kb-workbench-theme"
    :style="workbenchStyle"
  >
    <GraphDatasetRail
      v-if="!isCompact"
      :datasets="datasets"
      :active-id="activeDatasetId"
      :loading="loadingDatasets"
      :is-admin="isAdmin"
      :health-online="health.online"
      :health-message="health.message"
      :search-query="searchQuery"
      :scope="scope"
      :stats="stats"
      @update:search-query="handleSearchQueryChange"
      @update:scope="handleScopeChange"
      @select="handleSelectDataset"
      @refresh="refreshCatalog"
    />

    <main class="kg-main">
      <div
        v-if="pageError"
        class="kg-page-error"
        role="alert"
      >
        <div class="kg-page-error__left">
          <el-icon><WarningFilled /></el-icon>
          <span>{{ pageError }}</span>
        </div>
        <div class="kg-page-error__actions">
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
        <header class="kg-header">
          <div class="kg-header__left">
            <el-button
              v-if="isCompact"
              size="small"
              text
              circle
              :aria-label="t('plugin.ai:knowledgeGraph.openDatasetList')"
              @click="mobileRailOpen = true"
            >
              <el-icon><Expand /></el-icon>
            </el-button>

            <div class="kg-header__titles">
              <div class="kg-header__name-row">
                <h1
                  class="kg-header__title"
                  :title="activeDataset.name"
                >
                  {{ activeDataset.name }}
                </h1>
                <span
                  class="kg-vis-badge"
                  :class="activeDataset.visibility === 'public' ? 'is-public' : 'is-private'"
                >
                  <el-icon :size="11">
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
              </div>

              <div class="kg-header__meta kb-tabular">
                <span>{{
                  t('plugin.ai:knowledgeBase.docCountShort', { count: activeDataset.documentCount })
                }}</span>
                <span class="kg-header__sep">·</span>
                <span>{{
                  t('plugin.ai:knowledgeBase.chunkCountShort', { count: activeDataset.chunkCount })
                }}</span>
                <template v-if="activeDataset.description">
                  <span class="kg-header__sep">·</span>
                  <span
                    class="kg-header__desc"
                    :title="activeDataset.description"
                  >
                    {{ activeDataset.description }}
                  </span>
                </template>
              </div>
            </div>
          </div>

          <div class="kg-header__right">
            <el-button
              size="small"
              plain
              @click="goToKnowledgeManage"
            >
              <el-icon><Document /></el-icon>
              <span>{{ t('plugin.ai:knowledgeGraph.goToKnowledgeManage') }}</span>
            </el-button>
          </div>
        </header>

        <section class="kg-body">
          <KnowledgeGraphExplorer
            ref="explorerRef"
            :dataset-id="activeDataset.id"
            mode="parent"
            :default-inspector-open="!isCompact"
          />
        </section>
      </template>

      <div
        v-else
        class="kg-empty-stage"
      >
        <div
          v-if="isCompact"
          class="kg-empty-stage__top"
        >
          <el-button
            size="small"
            @click="mobileRailOpen = true"
          >
            <el-icon><Expand /></el-icon>
            <span>{{ t('plugin.ai:knowledgeGraph.openDatasetList') }}</span>
          </el-button>
        </div>

        <div class="kg-empty-stage__card">
          <el-icon
            class="kg-empty-stage__icon"
            :size="36"
          >
            <Share />
          </el-icon>
          <h2 class="kg-empty-stage__title">
            {{ t('plugin.ai:knowledgeGraph.selectDatasetTitle') }}
          </h2>
          <p class="kg-empty-stage__desc">
            {{ t('plugin.ai:knowledgeGraph.selectDatasetDesc') }}
          </p>
          <el-button
            type="primary"
            plain
            @click="goToKnowledgeManage"
          >
            <el-icon><Document /></el-icon>
            <span>{{ t('plugin.ai:knowledgeGraph.goToKnowledgeManage') }}</span>
          </el-button>
        </div>
      </div>
    </main>

    <el-drawer
      v-if="isCompact"
      v-model="mobileRailOpen"
      direction="ltr"
      :with-header="false"
      size="316px"
      class="kb-drawer"
    >
      <GraphDatasetRail
        style="width: 100%"
        :datasets="datasets"
        :active-id="activeDatasetId"
        :loading="loadingDatasets"
        :is-admin="isAdmin"
        :health-online="health.online"
        :health-message="health.message"
        :search-query="searchQuery"
        :scope="scope"
        :stats="stats"
        @update:search-query="handleSearchQueryChange"
        @update:scope="handleScopeChange"
        @select="handleSelectDatasetMobile"
        @refresh="refreshCatalog"
      />
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, onActivated, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Close,
  Document,
  Expand,
  Lock,
  Share,
  Unlock,
  WarningFilled,
} from '@element-plus/icons-vue'
import useUserStore from '@/store/modules/user'
import { useI18n } from '../../i18n'
import { getKnowledgeHealth, listDatasets } from '../../api/knowledge'
import { extractErrorMessage } from '../../utils/knowledge/format'
import GraphDatasetRail from './components/GraphDatasetRail.vue'
import KnowledgeGraphExplorer from './components/KnowledgeGraphExplorer.vue'
import '../knowledge/theme.css'

defineOptions({ name: 'KnowledgeGraph' })

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const rootRef = ref(null)
const explorerRef = ref(null)
const topOffset = ref(84)
const viewportWidth = ref(typeof window !== 'undefined' ? window.innerWidth : 1280)
const isCompact = computed(() => viewportWidth.value < 960)
const mobileRailOpen = ref(false)

const workbenchStyle = computed(() => ({
  height: `calc(100dvh - ${topOffset.value}px)`,
}))

const serverIsAdmin = ref(null)
const isAdmin = computed(() => {
  if (serverIsAdmin.value !== null) return serverIsAdmin.value
  const roles = userStore.roles || []
  const perms = userStore.permissions || []
  return Number(userStore.id) === 1 || roles.includes('admin') || perms.includes('*:*:*')
})

const health = reactive({
  online: true,
  message: '',
})
const pageError = ref('')

const datasets = ref([])
const stats = ref({ all: 0, mine: 0, public: 0, private: 0 })
const loadingDatasets = ref(false)
const searchQuery = ref('')
const scope = ref('all')
const activeDatasetId = ref('')

let searchDebounceTimer = null

const activeDataset = computed(
  () => datasets.value.find((item) => item.id === activeDatasetId.value) || null
)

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

async function fetchHealth() {
  try {
    const res = await getKnowledgeHealth()
    const d = res?.data || {}
    health.online = Boolean(d.online)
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
    pageError.value = ''
    health.online = true

    const routeDatasetId = String(route.query?.datasetId || '').trim()
    const validIds = new Set(rows.map((r) => r.id))

    if (routeDatasetId && validIds.has(routeDatasetId) && !activeDatasetId.value) {
      activeDatasetId.value = routeDatasetId
    } else if (
      !preserveSelection ||
      !activeDatasetId.value ||
      !validIds.has(activeDatasetId.value)
    ) {
      activeDatasetId.value = rows[0]?.id || ''
    }
  } catch (error) {
    pageError.value = extractErrorMessage(error, t('plugin.ai:knowledgeBase.loadDatasetsFailed'))
  } finally {
    loadingDatasets.value = false
  }
}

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
  if (!item?.id) return
  activeDatasetId.value = item.id
}

function handleSelectDatasetMobile(item) {
  handleSelectDataset(item)
  mobileRailOpen.value = false
}

function goToKnowledgeManage() {
  router.push('/knowledge/index')
}

async function refreshCatalog() {
  await fetchDatasets({ preserveSelection: true })
}

async function refreshAll() {
  await Promise.all([fetchHealth(), fetchDatasets({ preserveSelection: true })])
}

watch(
  () => route.query?.datasetId,
  (val) => {
    const id = String(val || '').trim()
    if (id && datasets.value.some((d) => d.id === id)) {
      activeDatasetId.value = id
    }
  }
)

onMounted(async () => {
  measureLayout()
  window.addEventListener('resize', measureLayout)
  await refreshAll()
})

onActivated(() => {
  measureLayout()
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', measureLayout)
  if (searchDebounceTimer) clearTimeout(searchDebounceTimer)
})
</script>

<style scoped>
.kg-page {
  display: flex;
  width: 100%;
  min-height: 540px;
  background: var(--kb-canvas);
  overflow: hidden;
}

.kg-main {
  flex: 1;
  min-width: 0;
  height: 100%;
  display: flex;
  flex-direction: column;
  background: var(--kb-canvas);
}

.kg-page-error {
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

.kg-page-error__left,
.kg-page-error__actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.kg-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 12px 20px;
  border-bottom: 1px solid var(--kb-border);
  background: var(--kb-surface);
}

.kg-header__left {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.kg-header__titles {
  min-width: 0;
}

.kg-header__name-row {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.kg-header__title {
  margin: 0;
  font-size: 16.5px;
  font-weight: 600;
  color: var(--kb-text);
  letter-spacing: -0.02em;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kg-vis-badge {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 1px 7px;
  border-radius: var(--kb-radius-pill);
  font-size: 11px;
  font-weight: 500;
  flex-shrink: 0;
}

.kg-vis-badge.is-public {
  background: var(--kb-success-soft);
  color: var(--kb-success);
}

.kg-vis-badge.is-private {
  background: var(--kb-fill);
  color: var(--kb-muted);
}

.kg-header__meta {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 2px;
  font-size: 12px;
  color: var(--kb-muted);
  min-width: 0;
}

.kg-header__sep {
  opacity: 0.45;
}

.kg-header__desc {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 48ch;
}

.kg-header__right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.kg-body {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.kg-empty-stage {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 24px;
}

.kg-empty-stage__top {
  align-self: flex-start;
  margin-bottom: 16px;
}

.kg-empty-stage__card {
  max-width: 440px;
  width: 100%;
  padding: 28px 30px;
  border-radius: var(--kb-radius-lg);
  border: 1px solid var(--kb-border);
  background: var(--kb-surface);
  text-align: center;
}

.kg-empty-stage__icon {
  color: var(--kb-accent);
  margin-bottom: 12px;
}

.kg-empty-stage__title {
  margin: 0 0 8px;
  font-size: 16px;
  font-weight: 600;
  color: var(--kb-text);
}

.kg-empty-stage__desc {
  margin: 0 0 18px;
  font-size: 13px;
  color: var(--kb-muted);
  line-height: 1.55;
}
</style>
