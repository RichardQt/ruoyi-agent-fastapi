<template>
  <aside class="kbc-rail">
    <div class="kbc-rail__head">
      <div class="kbc-rail__title-row">
        <div class="kbc-rail__title-group">
          <h2 class="kbc-rail__title">{{ t('plugin.ai:knowledgeChat.title') }}</h2>
          <el-tooltip
            :content="
              healthOnline
                ? t('plugin.ai:knowledgeBase.serviceOnlineTip')
                : healthMessage || t('plugin.ai:knowledgeBase.serviceOfflineTip')
            "
            placement="bottom"
          >
            <span
              class="kbc-dot"
              :class="healthOnline ? 'is-online' : 'is-offline'"
            />
          </el-tooltip>
        </div>

        <el-button
          type="primary"
          size="small"
          @click="$emit('new-session')"
        >
          <el-icon><Plus /></el-icon>
          <span>{{ t('plugin.ai:knowledgeChat.newChat') }}</span>
        </el-button>
      </div>

      <div class="kbc-rail__role-strip">
        <span
          class="kbc-role-chip"
          :class="isAdmin ? 'is-admin' : 'is-user'"
        >
          <el-icon :size="12">
            <Key v-if="isAdmin" />
            <User v-else />
          </el-icon>
          <span>
            {{
              isAdmin
                ? t('plugin.ai:knowledgeBase.roleAdmin')
                : t('plugin.ai:knowledgeChat.roleEmployee')
            }}
          </span>
        </span>
        <span class="kbc-rail__role-hint">
          {{
            isAdmin
              ? t('plugin.ai:knowledgeChat.roleAdminHint')
              : t('plugin.ai:knowledgeChat.roleEmployeeHint')
          }}
        </span>
      </div>

      <div
        class="kbc-rail__tabs"
        role="tablist"
      >
        <button
          type="button"
          role="tab"
          class="kbc-rail-tab"
          :class="{ 'is-active': activeTab === 'datasets' }"
          :aria-selected="activeTab === 'datasets'"
          @click="activeTab = 'datasets'"
        >
          <span>{{ t('plugin.ai:knowledgeChat.tabDatasets') }}</span>
          <span class="kbc-rail-tab__badge kb-tabular">
            {{ selectedDatasetIds.length }}/{{ datasets.length }}
          </span>
        </button>

        <button
          type="button"
          role="tab"
          class="kbc-rail-tab"
          :class="{ 'is-active': activeTab === 'sessions' }"
          :aria-selected="activeTab === 'sessions'"
          @click="activeTab = 'sessions'"
        >
          <span>{{ t('plugin.ai:knowledgeChat.tabSessions') }}</span>
          <span class="kbc-rail-tab__badge kb-tabular">{{ sessions.length }}</span>
        </button>
      </div>
    </div>

    <!-- Datasets Multi-Select Tab -->
    <div
      v-if="activeTab === 'datasets'"
      class="kbc-rail__pane"
    >
      <div class="kbc-kb-controls">
        <el-input
          v-model="searchQuery"
          :placeholder="t('plugin.ai:knowledgeBase.searchDatasetsPlaceholder')"
          clearable
          size="small"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <div class="kbc-scope-row">
          <div class="kbc-scopes">
            <button
              v-for="tab in scopeTabs"
              :key="tab.value"
              type="button"
              class="kbc-scope-pill"
              :class="{ 'is-active': scope === tab.value }"
              @click="scope = tab.value"
            >
              <span>{{ tab.label }}</span>
              <span class="kb-tabular">{{ tab.count }}</span>
            </button>
          </div>
        </div>

        <div class="kbc-bulk-row">
          <span class="kbc-bulk-summary kb-tabular">
            {{
              t('plugin.ai:knowledgeChat.selectedKbSummary', { count: selectedDatasetIds.length })
            }}
          </span>
          <div class="kbc-bulk-actions">
            <el-button
              link
              type="primary"
              size="small"
              :disabled="filteredDatasets.length === 0"
              @click="selectAllFiltered"
            >
              {{ t('plugin.ai:knowledgeChat.selectAll') }}
            </el-button>
            <el-button
              link
              size="small"
              :disabled="selectedDatasetIds.length === 0"
              @click="$emit('update:selectedDatasetIds', [])"
            >
              {{ t('plugin.ai:knowledgeChat.clearAll') }}
            </el-button>
            <el-button
              link
              size="small"
              :loading="loading"
              @click="$emit('refresh')"
            >
              <el-icon><Refresh /></el-icon>
            </el-button>
          </div>
        </div>
      </div>

      <div class="kbc-rail__scroll">
        <div
          v-if="loading && datasets.length === 0"
          class="kbc-skeletons"
          aria-hidden="true"
        >
          <div
            v-for="n in 5"
            :key="n"
            class="kbc-skel-item"
          />
        </div>

        <div
          v-else-if="filteredDatasets.length === 0"
          class="kbc-empty"
        >
          <el-icon
            :size="26"
            class="kbc-empty__icon"
          >
            <FolderOpened />
          </el-icon>
          <p class="kbc-empty__title">
            {{
              searchQuery
                ? t('plugin.ai:knowledgeBase.noMatchingDatasets')
                : t('plugin.ai:knowledgeChat.noAccessibleKbs')
            }}
          </p>
          <p class="kbc-empty__desc">
            {{ t('plugin.ai:knowledgeChat.noAccessibleKbsHint') }}
          </p>
        </div>

        <div
          v-else
          class="kbc-kb-list"
        >
          <div
            v-for="item in filteredDatasets"
            :key="item.id"
            class="kbc-kb-item"
            :class="{ 'is-selected': selectedSet.has(item.id) }"
            role="checkbox"
            :aria-checked="selectedSet.has(item.id)"
            tabindex="0"
            @click="toggleDataset(item.id)"
            @keydown.space.prevent="toggleDataset(item.id)"
            @keydown.enter.prevent="toggleDataset(item.id)"
          >
            <el-checkbox
              :model-value="selectedSet.has(item.id)"
              class="kbc-kb-item__check"
              @click.stop
              @change="() => toggleDataset(item.id)"
            />

            <div class="kbc-kb-item__body">
              <div class="kbc-kb-item__top">
                <span
                  class="kbc-kb-item__name"
                  :title="item.name"
                >
                  {{ item.name }}
                </span>
                <span
                  class="kbc-vis-pill"
                  :class="item.visibility === 'public' ? 'is-public' : 'is-private'"
                >
                  <el-icon :size="10">
                    <Unlock v-if="item.visibility === 'public'" />
                    <Lock v-else />
                  </el-icon>
                  <span>
                    {{
                      item.visibility === 'public'
                        ? t('plugin.ai:knowledgeBase.visibilityPublic')
                        : t('plugin.ai:knowledgeBase.visibilityPrivate')
                    }}
                  </span>
                </span>
              </div>

              <div class="kbc-kb-item__meta kb-tabular">
                <span class="kbc-kb-item__owner">
                  <span>{{ item.ownerUserName }}</span>
                  <span
                    v-if="item.isOwner"
                    class="kbc-micro-tag is-mine"
                  >
                    {{ t('plugin.ai:knowledgeBase.tagMine') }}
                  </span>
                  <span
                    v-else-if="item.ownerIsAdmin"
                    class="kbc-micro-tag is-admin"
                  >
                    {{ t('plugin.ai:knowledgeBase.tagAdmin') }}
                  </span>
                </span>
                <span class="kbc-sep">·</span>
                <span>{{
                  t('plugin.ai:knowledgeBase.docCountShort', { count: item.documentCount })
                }}</span>
                <span class="kbc-sep">·</span>
                <span :class="{ 'is-warn': item.chunkCount === 0 }">
                  {{
                    item.chunkCount > 0
                      ? t('plugin.ai:knowledgeBase.chunkCountShort', { count: item.chunkCount })
                      : t('plugin.ai:knowledgeChat.noChunksHint')
                  }}
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Session History Tab -->
    <div
      v-else
      class="kbc-rail__pane"
    >
      <div class="kbc-rail__scroll">
        <div
          v-if="sessions.length === 0"
          class="kbc-empty"
        >
          <el-icon
            :size="26"
            class="kbc-empty__icon"
          >
            <ChatDotRound />
          </el-icon>
          <p class="kbc-empty__title">{{ t('plugin.ai:knowledgeChat.noSessionsYet') }}</p>
          <p class="kbc-empty__desc">{{ t('plugin.ai:knowledgeChat.noSessionsHint') }}</p>
        </div>

        <div
          v-else
          class="kbc-session-list"
        >
          <div
            v-for="session in sessions"
            :key="session.id"
            class="kbc-session-item"
            :class="{ 'is-active': session.id === activeSessionId }"
            role="button"
            tabindex="0"
            @click="$emit('select-session', session.id)"
            @keydown.enter.prevent="$emit('select-session', session.id)"
          >
            <div class="kbc-session-item__main">
              <div
                class="kbc-session-item__title"
                :title="session.title"
              >
                {{ session.title || t('plugin.ai:knowledgeChat.untitledChat') }}
              </div>
              <div class="kbc-session-item__meta kb-tabular">
                <span>{{
                  t('plugin.ai:knowledgeChat.sessionKbCount', {
                    count: session.datasetIds?.length || 0,
                  })
                }}</span>
                <span class="kbc-sep">·</span>
                <span>{{
                  t('plugin.ai:knowledgeChat.sessionMsgCount', {
                    count: session.messages?.length || 0,
                  })
                }}</span>
              </div>
            </div>

            <div
              class="kbc-session-item__actions"
              @click.stop
            >
              <el-button
                link
                size="small"
                :title="t('plugin.ai:agentChat.rename')"
                @click="$emit('rename-session', session)"
              >
                <el-icon><Edit /></el-icon>
              </el-button>
              <el-button
                link
                type="danger"
                size="small"
                :title="t('plugin.ai:delete')"
                @click="$emit('delete-session', session)"
              >
                <el-icon><Delete /></el-icon>
              </el-button>
            </div>
          </div>
        </div>
      </div>
    </div>
  </aside>
</template>

<script setup>
import { computed, ref } from 'vue'
import {
  ChatDotRound,
  Delete,
  Edit,
  FolderOpened,
  Key,
  Lock,
  Plus,
  Refresh,
  Search,
  Unlock,
  User,
} from '@element-plus/icons-vue'
import { useI18n } from '../../../i18n'

const props = defineProps({
  datasets: { type: Array, default: () => [] },
  selectedDatasetIds: { type: Array, default: () => [] },
  stats: {
    type: Object,
    default: () => ({ all: 0, mine: 0, public: 0, private: 0 }),
  },
  isAdmin: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  healthOnline: { type: Boolean, default: true },
  healthMessage: { type: String, default: '' },
  sessions: { type: Array, default: () => [] },
  activeSessionId: { type: String, default: '' },
})

const emit = defineEmits([
  'update:selectedDatasetIds',
  'refresh',
  'new-session',
  'select-session',
  'rename-session',
  'delete-session',
])

const { t } = useI18n()

const activeTab = ref('datasets')
const searchQuery = ref('')
const scope = ref('all')

const selectedSet = computed(() => new Set(props.selectedDatasetIds || []))

const scopeTabs = computed(() => {
  const s = props.stats || { all: 0, mine: 0, public: 0, private: 0 }
  if (props.isAdmin) {
    return [
      { value: 'all', label: t('plugin.ai:knowledgeBase.scopeAll'), count: s.all },
      { value: 'mine', label: t('plugin.ai:knowledgeBase.scopeMine'), count: s.mine },
      { value: 'public', label: t('plugin.ai:knowledgeBase.scopePublic'), count: s.public },
      { value: 'private', label: t('plugin.ai:knowledgeBase.scopePrivate'), count: s.private },
    ]
  }
  return [
    { value: 'all', label: t('plugin.ai:knowledgeBase.scopeVisible'), count: s.all },
    { value: 'mine', label: t('plugin.ai:knowledgeBase.scopeMine'), count: s.mine },
    { value: 'public', label: t('plugin.ai:knowledgeBase.scopePublic'), count: s.public },
  ]
})

const filteredDatasets = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  return (props.datasets || []).filter((item) => {
    if (scope.value === 'mine' && !item.isOwner) return false
    if (scope.value === 'public' && item.visibility !== 'public') return false
    if (scope.value === 'private' && item.visibility !== 'private') return false
    if (
      q &&
      !String(item.name || '')
        .toLowerCase()
        .includes(q)
    )
      return false
    return true
  })
})

function toggleDataset(id) {
  const next = new Set(props.selectedDatasetIds || [])
  if (next.has(id)) {
    next.delete(id)
  } else {
    next.add(id)
  }
  emit('update:selectedDatasetIds', Array.from(next))
}

function selectAllFiltered() {
  const next = new Set(props.selectedDatasetIds || [])
  for (const item of filteredDatasets.value) {
    next.add(item.id)
  }
  emit('update:selectedDatasetIds', Array.from(next))
}

defineExpose({
  openDatasetsTab() {
    activeTab.value = 'datasets'
  },
})
</script>

<style scoped>
.kbc-rail {
  display: flex;
  flex-direction: column;
  width: 304px;
  height: 100%;
  background: var(--kb-rail);
  border-right: 1px solid var(--kb-border);
  flex-shrink: 0;
}

.kbc-rail__head {
  padding: 14px 14px 10px;
  border-bottom: 1px solid var(--kb-border);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.kbc-rail__title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.kbc-rail__title-group {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.kbc-rail__title {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--kb-text);
  letter-spacing: -0.015em;
}

.kbc-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.kbc-dot.is-online {
  background: var(--kb-success);
  box-shadow: 0 0 0 3px var(--kb-success-soft);
}

.kbc-dot.is-offline {
  background: var(--kb-danger);
  box-shadow: 0 0 0 3px var(--kb-danger-soft);
}

.kbc-rail__role-strip {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--kb-muted);
}

.kbc-role-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 7px;
  border-radius: var(--kb-radius-xs);
  font-size: 11px;
  font-weight: 600;
  flex-shrink: 0;
}

.kbc-role-chip.is-admin {
  background: var(--kb-accent-soft);
  color: var(--kb-accent);
  border: 1px solid var(--kb-accent-border);
}

.kbc-role-chip.is-user {
  background: var(--kb-fill);
  color: var(--kb-ink-secondary);
  border: 1px solid var(--kb-border);
}

.kbc-rail__role-hint {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kbc-rail__tabs {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 4px;
  padding: 3px;
  border-radius: var(--kb-radius-sm);
  background: var(--kb-fill);
}

.kbc-rail-tab {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 6px 8px;
  border: none;
  border-radius: var(--kb-radius-xs);
  background: transparent;
  color: var(--kb-muted);
  font-size: 12.5px;
  font-weight: 500;
  cursor: pointer;
  transition:
    background-color 140ms var(--kb-ease),
    color 140ms var(--kb-ease);
}

.kbc-rail-tab.is-active {
  background: var(--kb-surface);
  color: var(--kb-text);
  box-shadow: var(--kb-shadow-xs);
}

.kbc-rail-tab__badge {
  font-size: 11px;
  color: var(--kb-muted);
}

.kbc-rail-tab.is-active .kbc-rail-tab__badge {
  color: var(--kb-accent);
  font-weight: 600;
}

.kbc-rail__pane {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.kbc-kb-controls {
  padding: 10px 12px 8px;
  border-bottom: 1px solid var(--kb-border);
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.kbc-scopes {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.kbc-scope-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 8px;
  border-radius: var(--kb-radius-pill);
  border: 1px solid var(--kb-border);
  background: transparent;
  color: var(--kb-muted);
  font-size: 11.5px;
  cursor: pointer;
}

.kbc-scope-pill.is-active {
  border-color: var(--kb-accent-border);
  background: var(--kb-accent-soft);
  color: var(--kb-accent);
  font-weight: 600;
}

.kbc-bulk-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  color: var(--kb-muted);
}

.kbc-bulk-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.kbc-rail__scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 8px;
}

.kbc-skeletons {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.kbc-skel-item {
  height: 54px;
  border-radius: var(--kb-radius-sm);
  background: var(--kb-fill);
}

.kbc-empty {
  padding: 36px 16px;
  text-align: center;
  color: var(--kb-muted);
}

.kbc-empty__icon {
  opacity: 0.55;
  margin-bottom: 8px;
}

.kbc-empty__title {
  margin: 0 0 4px;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--kb-text);
}

.kbc-empty__desc {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
}

.kbc-kb-list,
.kbc-session-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.kbc-kb-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 9px 10px;
  border-radius: var(--kb-radius-sm);
  border: 1px solid transparent;
  cursor: pointer;
  transition:
    background-color 140ms var(--kb-ease),
    border-color 140ms var(--kb-ease);
}

.kbc-kb-item:hover {
  background: var(--kb-fill);
}

.kbc-kb-item.is-selected {
  background: var(--kb-accent-soft);
  border-color: var(--kb-accent-border);
}

.kbc-kb-item__check {
  height: 20px;
  flex-shrink: 0;
}

.kbc-kb-item__body {
  flex: 1;
  min-width: 0;
}

.kbc-kb-item__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  margin-bottom: 3px;
}

.kbc-kb-item__name {
  font-size: 13px;
  font-weight: 600;
  color: var(--kb-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kbc-vis-pill {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 1px 6px;
  border-radius: var(--kb-radius-pill);
  font-size: 10.5px;
  font-weight: 500;
  flex-shrink: 0;
}

.kbc-vis-pill.is-public {
  background: var(--kb-success-soft);
  color: var(--kb-success);
}

.kbc-vis-pill.is-private {
  background: var(--kb-fill);
  color: var(--kb-muted);
}

.kbc-kb-item__meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
  font-size: 11.5px;
  color: var(--kb-muted);
}

.kbc-kb-item__owner {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  max-width: 118px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kbc-micro-tag {
  padding: 0 4px;
  border-radius: 4px;
  font-size: 10px;
  font-weight: 600;
  line-height: 15px;
}

.kbc-micro-tag.is-mine {
  background: var(--kb-accent-soft);
  color: var(--kb-accent);
}

.kbc-micro-tag.is-admin {
  background: var(--kb-warning-soft);
  color: var(--kb-warning);
}

.kbc-sep {
  opacity: 0.45;
}

.is-warn {
  color: var(--kb-warning);
}

.kbc-session-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 9px 10px;
  border-radius: var(--kb-radius-sm);
  border: 1px solid transparent;
  cursor: pointer;
}

.kbc-session-item:hover {
  background: var(--kb-fill);
}

.kbc-session-item.is-active {
  background: var(--kb-accent-soft);
  border-color: var(--kb-accent-border);
}

.kbc-session-item__main {
  flex: 1;
  min-width: 0;
}

.kbc-session-item__title {
  font-size: 13px;
  font-weight: 500;
  color: var(--kb-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  margin-bottom: 2px;
}

.kbc-session-item__meta {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
  color: var(--kb-muted);
}

.kbc-session-item__actions {
  display: flex;
  align-items: center;
  gap: 2px;
  opacity: 0;
  transition: opacity 120ms var(--kb-ease);
}

.kbc-session-item:hover .kbc-session-item__actions,
.kbc-session-item.is-active .kbc-session-item__actions {
  opacity: 1;
}
</style>
