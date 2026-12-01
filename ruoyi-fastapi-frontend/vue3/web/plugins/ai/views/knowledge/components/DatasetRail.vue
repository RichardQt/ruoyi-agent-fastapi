<template>
  <aside class="kb-rail">
    <div class="kb-rail__head">
      <div class="kb-rail__title-row">
        <div class="kb-rail__title-group">
          <h2 class="kb-rail__title">{{ t('plugin.ai:knowledgeBase.title') }}</h2>
          <el-tooltip
            :content="
              healthOnline
                ? t('plugin.ai:knowledgeBase.serviceOnlineTip')
                : healthMessage || t('plugin.ai:knowledgeBase.serviceOfflineTip')
            "
            placement="bottom"
          >
            <span
              class="kb-rail__dot"
              :class="healthOnline ? 'is-online' : 'is-offline'"
              :aria-label="
                healthOnline
                  ? t('plugin.ai:knowledgeBase.serviceOnline')
                  : t('plugin.ai:knowledgeBase.serviceOffline')
              "
            />
          </el-tooltip>
        </div>

        <div class="kb-rail__head-actions">
          <el-tooltip
            v-if="isAdmin"
            :content="t('plugin.ai:knowledgeBase.syncRagflowTip')"
            placement="bottom"
          >
            <el-button
              size="small"
              text
              circle
              :loading="syncing"
              :aria-label="t('plugin.ai:knowledgeBase.syncRagflow')"
              @click="$emit('sync')"
            >
              <el-icon><Refresh /></el-icon>
            </el-button>
          </el-tooltip>
          <el-button
            type="primary"
            size="small"
            @click="$emit('create')"
          >
            <el-icon><Plus /></el-icon>
            <span>{{ t('plugin.ai:knowledgeBase.create') }}</span>
          </el-button>
        </div>
      </div>

      <div class="kb-rail__role-strip">
        <span
          class="kb-role-chip"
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
                : t('plugin.ai:knowledgeBase.roleUser')
            }}
          </span>
        </span>
        <span class="kb-rail__role-hint">
          {{
            isAdmin
              ? t('plugin.ai:knowledgeBase.roleAdminHint')
              : t('plugin.ai:knowledgeBase.roleUserHint')
          }}
        </span>
      </div>

      <el-input
        :model-value="searchQuery"
        :placeholder="t('plugin.ai:knowledgeBase.searchDatasetsPlaceholder')"
        clearable
        size="small"
        class="kb-rail__search"
        @update:model-value="$emit('update:searchQuery', $event)"
      >
        <template #prefix>
          <el-icon><Search /></el-icon>
        </template>
      </el-input>

      <div
        class="kb-rail__scopes"
        role="tablist"
        :aria-label="t('plugin.ai:knowledgeBase.scopeFilter')"
      >
        <button
          v-for="tab in scopeTabs"
          :key="tab.value"
          type="button"
          role="tab"
          class="kb-scope-tab"
          :class="{ 'is-active': scope === tab.value }"
          :aria-selected="scope === tab.value"
          @click="$emit('update:scope', tab.value)"
        >
          <span>{{ tab.label }}</span>
          <span class="kb-scope-tab__count kb-tabular">{{ tab.count }}</span>
        </button>
      </div>
    </div>

    <div
      v-if="selectedIds.length > 0"
      class="kb-rail__batch-bar"
    >
      <span class="kb-tabular">
        {{ t('plugin.ai:knowledgeBase.selectedCount', { count: selectedIds.length }) }}
      </span>
      <div class="kb-rail__batch-actions">
        <el-button
          link
          size="small"
          @click="$emit('clear-selection')"
        >
          {{ t('plugin.ai:knowledgeBase.clearSelection') }}
        </el-button>
        <el-button
          type="danger"
          size="small"
          plain
          @click="$emit('batch-delete', selectedIds)"
        >
          {{ t('plugin.ai:knowledgeBase.batchDelete') }}
        </el-button>
      </div>
    </div>

    <div class="kb-rail__list">
      <div
        v-if="loading && datasets.length === 0"
        class="kb-rail__skeletons"
        aria-hidden="true"
      >
        <div
          v-for="n in 6"
          :key="n"
          class="kb-rail-skeleton"
        >
          <div class="kb-rail-skeleton__line is-title" />
          <div class="kb-rail-skeleton__line is-sub" />
        </div>
      </div>

      <div
        v-else-if="datasets.length === 0"
        class="kb-rail__empty"
      >
        <el-icon
          class="kb-rail__empty-icon"
          :size="28"
        >
          <FolderOpened />
        </el-icon>
        <p class="kb-rail__empty-title">
          {{
            searchQuery
              ? t('plugin.ai:knowledgeBase.noMatchingDatasets')
              : t('plugin.ai:knowledgeBase.noDatasetsYet')
          }}
        </p>
        <p class="kb-rail__empty-desc">
          {{
            searchQuery
              ? t('plugin.ai:knowledgeBase.tryClearFilter')
              : t('plugin.ai:knowledgeBase.noDatasetsGuide')
          }}
        </p>
        <el-button
          v-if="!searchQuery"
          type="primary"
          size="small"
          plain
          @click="$emit('create')"
        >
          {{ t('plugin.ai:knowledgeBase.createFirstDataset') }}
        </el-button>
      </div>

      <div
        v-else
        class="kb-rail__items"
      >
        <div
          v-for="item in datasets"
          :key="item.id"
          class="kb-dataset-row"
          :class="{
            'is-active': item.id === activeId,
            'is-checked': selectedIds.includes(item.id),
          }"
          role="button"
          tabindex="0"
          @click="$emit('select', item)"
          @keydown.enter.prevent="$emit('select', item)"
        >
          <div
            v-if="item.canManage"
            class="kb-dataset-row__check"
            @click.stop
          >
            <el-checkbox
              :model-value="selectedIds.includes(item.id)"
              @change="(checked) => $emit('toggle-select', item.id, checked)"
            />
          </div>
          <div
            v-else
            class="kb-dataset-row__readonly-slot"
            :title="t('plugin.ai:knowledgeBase.readOnlyTooltip')"
          >
            <el-icon :size="13"><View /></el-icon>
          </div>

          <div class="kb-dataset-row__body">
            <div class="kb-dataset-row__top">
              <span
                class="kb-dataset-row__name"
                :title="item.name"
              >
                {{ item.name }}
              </span>
              <span
                class="kb-vis-pill"
                :class="item.visibility === 'public' ? 'is-public' : 'is-private'"
              >
                <el-icon :size="11">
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

            <div class="kb-dataset-row__meta kb-tabular">
              <span class="kb-dataset-row__owner">
                <span>{{ item.ownerUserName }}</span>
                <span
                  v-if="item.isOwner"
                  class="kb-micro-tag is-mine"
                >
                  {{ t('plugin.ai:knowledgeBase.tagMine') }}
                </span>
                <span
                  v-else-if="item.ownerIsAdmin"
                  class="kb-micro-tag is-admin"
                >
                  {{ t('plugin.ai:knowledgeBase.tagAdmin') }}
                </span>
              </span>
              <span class="kb-dataset-row__sep">·</span>
              <span>{{
                t('plugin.ai:knowledgeBase.docCountShort', { count: item.documentCount })
              }}</span>
              <span class="kb-dataset-row__sep">·</span>
              <span>{{
                t('plugin.ai:knowledgeBase.chunkCountShort', { count: item.chunkCount })
              }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </aside>
</template>

<script setup>
import { computed } from 'vue'
import {
  FolderOpened,
  Key,
  Lock,
  Plus,
  Refresh,
  Search,
  Unlock,
  User,
  View,
} from '@element-plus/icons-vue'
import { useI18n } from '../../../i18n'

const props = defineProps({
  datasets: { type: Array, default: () => [] },
  activeId: { type: String, default: '' },
  loading: { type: Boolean, default: false },
  syncing: { type: Boolean, default: false },
  isAdmin: { type: Boolean, default: false },
  healthOnline: { type: Boolean, default: true },
  healthMessage: { type: String, default: '' },
  searchQuery: { type: String, default: '' },
  scope: { type: String, default: 'all' },
  stats: {
    type: Object,
    default: () => ({ all: 0, mine: 0, public: 0, private: 0 }),
  },
  selectedIds: { type: Array, default: () => [] },
})

defineEmits([
  'update:searchQuery',
  'update:scope',
  'select',
  'create',
  'sync',
  'toggle-select',
  'clear-selection',
  'batch-delete',
])

const { t } = useI18n()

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
</script>

<style scoped>
.kb-rail {
  display: flex;
  flex-direction: column;
  width: var(--kb-rail-width);
  height: 100%;
  background: var(--kb-rail);
  border-right: 1px solid var(--kb-border);
  flex-shrink: 0;
}

.kb-rail__head {
  padding: 14px 14px 10px;
  border-bottom: 1px solid var(--kb-border);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.kb-rail__title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.kb-rail__title-group {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.kb-rail__title {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--kb-text);
  letter-spacing: -0.015em;
}

.kb-rail__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.kb-rail__dot.is-online {
  background: var(--kb-success);
  box-shadow: 0 0 0 3px var(--kb-success-soft);
}

.kb-rail__dot.is-offline {
  background: var(--kb-danger);
  box-shadow: 0 0 0 3px var(--kb-danger-soft);
}

.kb-rail__head-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.kb-rail__role-strip {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--kb-muted);
}

.kb-role-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 7px;
  border-radius: var(--kb-radius-xs);
  font-size: 11px;
  font-weight: 600;
  flex-shrink: 0;
}

.kb-role-chip.is-admin {
  background: var(--kb-accent-soft);
  color: var(--kb-accent);
  border: 1px solid var(--kb-accent-border);
}

.kb-role-chip.is-user {
  background: var(--kb-fill);
  color: var(--kb-ink-secondary);
  border: 1px solid var(--kb-border);
}

.kb-rail__role-hint {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kb-rail__scopes {
  display: flex;
  gap: 4px;
  padding: 3px;
  border-radius: var(--kb-radius-sm);
  background: var(--kb-fill);
}

.kb-scope-tab {
  flex: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  padding: 5px 6px;
  border: none;
  border-radius: var(--kb-radius-xs);
  background: transparent;
  color: var(--kb-muted);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  transition:
    background-color 140ms var(--kb-ease),
    color 140ms var(--kb-ease);
}

.kb-scope-tab:hover {
  color: var(--kb-text);
}

.kb-scope-tab.is-active {
  background: var(--kb-surface);
  color: var(--kb-text);
  box-shadow: var(--kb-shadow-xs);
}

.kb-scope-tab__count {
  font-size: 11px;
  color: var(--kb-muted);
}

.kb-scope-tab.is-active .kb-scope-tab__count {
  color: var(--kb-accent);
  font-weight: 600;
}

.kb-rail__batch-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 14px;
  background: var(--kb-accent-soft);
  border-bottom: 1px solid var(--kb-accent-border);
  font-size: 12px;
  color: var(--kb-text);
}

.kb-rail__batch-actions {
  display: flex;
  align-items: center;
  gap: 6px;
}

.kb-rail__list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 8px;
}

.kb-rail__skeletons {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 4px;
}

.kb-rail-skeleton {
  padding: 12px;
  border-radius: var(--kb-radius-sm);
  background: var(--kb-fill-subtle);
  border: 1px solid var(--kb-border);
}

.kb-rail-skeleton__line {
  height: 11px;
  border-radius: 4px;
  background: var(--kb-fill);
}

.kb-rail-skeleton__line.is-title {
  width: 68%;
  margin-bottom: 8px;
}

.kb-rail-skeleton__line.is-sub {
  width: 46%;
}

.kb-rail__empty {
  padding: 40px 16px;
  text-align: center;
  color: var(--kb-muted);
}

.kb-rail__empty-icon {
  color: var(--kb-muted);
  opacity: 0.6;
  margin-bottom: 10px;
}

.kb-rail__empty-title {
  margin: 0 0 6px;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--kb-text);
}

.kb-rail__empty-desc {
  margin: 0 0 14px;
  font-size: 12px;
  line-height: 1.5;
}

.kb-rail__items {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.kb-dataset-row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 10px 10px;
  border-radius: var(--kb-radius-sm);
  border: 1px solid transparent;
  cursor: pointer;
  transition:
    background-color 140ms var(--kb-ease),
    border-color 140ms var(--kb-ease);
}

.kb-dataset-row:hover {
  background: var(--kb-fill);
}

.kb-dataset-row:focus-visible {
  outline: 2px solid var(--kb-accent);
  outline-offset: -2px;
}

.kb-dataset-row.is-active {
  background: var(--kb-accent-soft);
  border-color: var(--kb-accent-border);
}

.kb-dataset-row__check {
  padding-top: 1px;
  flex-shrink: 0;
}

.kb-dataset-row__readonly-slot {
  width: 14px;
  height: 20px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--kb-muted);
  flex-shrink: 0;
}

.kb-dataset-row__body {
  flex: 1;
  min-width: 0;
}

.kb-dataset-row__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  margin-bottom: 4px;
}

.kb-dataset-row__name {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--kb-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kb-vis-pill {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 1px 6px;
  border-radius: var(--kb-radius-pill);
  font-size: 11px;
  font-weight: 500;
  flex-shrink: 0;
}

.kb-vis-pill.is-public {
  background: var(--kb-success-soft);
  color: var(--kb-success);
}

.kb-vis-pill.is-private {
  background: var(--kb-fill);
  color: var(--kb-muted);
}

.kb-dataset-row__meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
  font-size: 11.5px;
  color: var(--kb-muted);
}

.kb-dataset-row__owner {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  max-width: 130px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kb-micro-tag {
  padding: 0 4px;
  border-radius: 4px;
  font-size: 10px;
  font-weight: 600;
  line-height: 16px;
}

.kb-micro-tag.is-mine {
  background: var(--kb-accent-soft);
  color: var(--kb-accent);
}

.kb-micro-tag.is-admin {
  background: var(--kb-warning-soft);
  color: var(--kb-warning);
}

.kb-dataset-row__sep {
  opacity: 0.45;
}
</style>
