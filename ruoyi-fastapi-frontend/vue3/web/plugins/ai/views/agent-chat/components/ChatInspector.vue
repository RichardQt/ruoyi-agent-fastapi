<template>
  <aside class="chat-inspector">
    <div class="chat-inspector__header">
      <div class="chat-inspector__title">
        <el-icon><DataAnalysis /></el-icon>
        <span>{{ t('plugin.ai:agentChat.inspectorTitle') }}</span>
      </div>
      <el-tooltip
        :content="t('plugin.ai:agentChat.collapseInspector')"
        placement="left"
        :show-after="300"
      >
        <button
          type="button"
          class="inspector-close"
          :aria-label="t('plugin.ai:agentChat.collapseInspector')"
          @click="$emit('close')"
        >
          <svg
            class="panel-icon"
            viewBox="0 0 16 16"
            fill="none"
            aria-hidden="true"
          >
            <rect
              x="1.75"
              y="2.25"
              width="12.5"
              height="11.5"
              rx="2.25"
              stroke="currentColor"
              stroke-width="1.35"
            />
            <path
              d="M10 2.5v11"
              stroke="currentColor"
              stroke-width="1.35"
            />
            <path
              d="M5 6.25 6.75 8 5 9.75"
              stroke="currentColor"
              stroke-width="1.35"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
          </svg>
        </button>
      </el-tooltip>
    </div>

    <div class="inspector-tabs-wrap">
      <nav
        class="inspector-tabs"
        role="tablist"
      >
        <button
          v-for="tab in tabs"
          :key="tab.key"
          type="button"
          role="tab"
          :aria-selected="activeTab === tab.key"
          :class="['inspector-tab', { 'is-active': activeTab === tab.key }]"
          @click="activeTab = tab.key"
        >
          <span>{{ tab.label }}</span>
          <span
            v-if="tab.count > 0"
            class="inspector-tab__badge"
            >{{ tab.count }}</span
          >
        </button>
      </nav>
    </div>

    <div class="chat-inspector__scroll">
      <!-- Tab 1: Details & Trace -->
      <template v-if="activeTab === 'trace'">
        <template v-if="message">
          <div class="reply-state">
            <span :class="['reply-state__dot', 'is-' + finishTone]" />
            <span>{{ finishLabel }}</span>
            <span
              v-if="message.metrics?.modelName"
              class="reply-state__model"
              >{{ message.metrics.modelName }}</span
            >
          </div>

          <div class="metric-grid">
            <div class="metric-tile">
              <span class="metric-tile__label">{{ t('plugin.ai:agentChat.metricsDuration') }}</span>
              <span class="metric-tile__value">{{ durationLabel || '—' }}</span>
            </div>
            <div class="metric-tile">
              <span class="metric-tile__label">{{ t('plugin.ai:agentChat.metricsTokens') }}</span>
              <span class="metric-tile__value">{{ tokenLabel }}</span>
            </div>
            <div class="metric-tile">
              <span class="metric-tile__label">{{ t('plugin.ai:agentChat.metricsTools') }}</span>
              <span class="metric-tile__value">{{ toolCount }}</span>
            </div>
          </div>

          <section class="inspector-section">
            <h3 class="inspector-section__title">{{ t('plugin.ai:agentChat.traceTitle') }}</h3>
            <div
              v-if="trace.length"
              class="trace"
            >
              <button
                v-for="item in trace"
                :key="item.key"
                type="button"
                class="trace-item"
                @click="$emit('focus-block', item.id)"
              >
                <span :class="['trace-item__dot', 'is-' + item.tone]" />
                <span class="trace-item__name">{{ item.label }}</span>
                <span class="trace-item__meta">{{ item.meta }}</span>
                <el-icon class="trace-item__go"><ArrowRight /></el-icon>
              </button>
            </div>
            <p
              v-else
              class="inspector-empty"
            >
              {{ t('plugin.ai:agentChat.traceEmpty') }}
            </p>
          </section>

          <section
            v-if="message.error"
            class="inspector-section"
          >
            <div class="inspector-error">
              <el-icon><WarningFilled /></el-icon>
              <span>{{ message.error }}</span>
            </div>
          </section>
        </template>

        <template v-else>
          <div class="inspector-empty-card">
            <el-icon><ChatLineRound /></el-icon>
            <p>{{ t('plugin.ai:agentChat.inspectorEmpty') }}</p>
          </div>
        </template>

        <section
          v-if="tasks.length"
          class="inspector-section"
        >
          <h3 class="inspector-section__title">{{ t('plugin.ai:agentChat.tasksTitle') }}</h3>
          <ul class="task-list">
            <li
              v-for="task in tasks"
              :key="task.id || task.subject"
              class="task-item"
            >
              <span :class="['task-dot', 'is-' + (task.status || 'pending')]" />
              <span class="task-subject">{{ task.subject || task.active_form || task.id }}</span>
            </li>
          </ul>
        </section>

        <section class="inspector-section">
          <h3 class="inspector-section__title">{{ t('plugin.ai:agentChat.workspaceInfo') }}</h3>
          <dl class="info-list">
            <div>
              <dt>{{ t('plugin.ai:agentChat.metricsModel') }}</dt>
              <dd>{{ modelCode || t('plugin.ai:agentChat.noModelSelected') }}</dd>
            </div>
            <div>
              <dt>{{ t('plugin.ai:agentChat.serviceLabel') }}</dt>
              <dd>
                <span :class="['status-dot', { 'is-online': online }]" />
                {{ online ? t('plugin.ai:agentChat.connected') : t('plugin.ai:agentChat.offline') }}
              </dd>
            </div>
            <div>
              <dt>{{ t('plugin.ai:agentChat.agentLabel') }}</dt>
              <dd>{{ agentName }}</dd>
            </div>
            <div v-if="hasSession">
              <dt>{{ t('plugin.ai:agentChat.permissionModeLabel') }}</dt>
              <dd>
                <el-tooltip
                  :content="
                    permissionMode === 'explore'
                      ? t('plugin.ai:agentChat.permissionExploreDesc')
                      : t('plugin.ai:agentChat.permissionDefaultDesc')
                  "
                  placement="left"
                >
                  <button
                    type="button"
                    class="perm-pill"
                    @click="
                      $emit(
                        'change-permission',
                        permissionMode === 'explore' ? 'default' : 'explore'
                      )
                    "
                  >
                    {{
                      permissionMode === 'explore'
                        ? t('plugin.ai:agentChat.permissionExplore')
                        : t('plugin.ai:agentChat.permissionDefault')
                    }}
                  </button>
                </el-tooltip>
              </dd>
            </div>
          </dl>
        </section>

        <section
          v-if="syncIssues.length"
          class="inspector-section"
        >
          <div class="sync-warning">
            <div class="sync-warning__head">
              <el-icon><WarningFilled /></el-icon>
              <span>{{ t('plugin.ai:agentChat.modelSyncWarning') }}</span>
            </div>
            <ul class="sync-warning__list">
              <li
                v-for="issue in syncIssues.slice(0, 3)"
                :key="issue.modelId"
              >
                <code>{{ issue.modelCode }}</code>
                <span>{{ issue.syncMessage || t('plugin.ai:agentChat.modelSyncFailed') }}</span>
              </li>
            </ul>
            <el-button
              v-hasPermi="['ai:agent:sync']"
              size="small"
              :loading="syncing"
              :icon="Refresh"
              class="sync-warning__action"
              @click="$emit('sync')"
            >
              {{ t('plugin.ai:agentChat.syncNow') }}
            </el-button>
          </div>
        </section>
      </template>

      <!-- Tab 2: MCP -->
      <template v-else-if="activeTab === 'mcp'">
        <p class="panel-desc">{{ t('plugin.ai:agentChat.mcpPanelDesc') }}</p>

        <div class="panel-toolbar">
          <el-input
            v-model="mcpQuery"
            clearable
            size="small"
            :prefix-icon="Search"
            :placeholder="t('plugin.ai:agentChat.mcpSearchPlaceholder')"
          />
          <el-button
            v-if="hasSession"
            size="small"
            :icon="Refresh"
            :loading="workspaceMcpsLoading"
            @click="$emit('refresh-mcps')"
          />
          <el-button
            type="primary"
            size="small"
            :icon="Plus"
            @click="$emit('open-mcp-dialog')"
          >
            {{ t('plugin.ai:agentChat.add') }}
          </el-button>
        </div>

        <div
          v-if="!hasSession"
          class="inspector-empty-card"
        >
          <el-icon><Connection /></el-icon>
          <p>{{ t('plugin.ai:agentChat.mcpNoSessionDesc') }}</p>
          <el-button
            size="small"
            type="primary"
            plain
            @click="$emit('open-mcp-dialog')"
          >
            {{ t('plugin.ai:agentChat.mcpManage') }}
          </el-button>
        </div>

        <div
          v-else-if="workspaceMcpsLoading && !workspaceMcps.length"
          class="panel-loading"
        >
          <el-skeleton
            :rows="3"
            animated
          />
        </div>

        <div
          v-else-if="!filteredMcps.length"
          class="inspector-empty-card"
        >
          <el-icon><Connection /></el-icon>
          <p class="empty-card__title">{{ t('plugin.ai:agentChat.mcpEmptyTitle') }}</p>
          <p>{{ t('plugin.ai:agentChat.mcpEmptyDesc') }}</p>
          <el-button
            size="small"
            type="primary"
            plain
            @click="$emit('open-mcp-dialog')"
          >
            {{ t('plugin.ai:agentChat.mcpManage') }}
          </el-button>
        </div>

        <div
          v-else
          class="resource-list"
        >
          <div
            v-for="mcp in filteredMcps"
            :key="mcp.name"
            class="panel-card"
          >
            <div class="panel-card__head">
              <div class="panel-card__title">
                <span
                  :class="['health-dot', mcp.is_healthy ? 'is-healthy' : 'is-unhealthy']"
                  :title="
                    mcp.is_healthy
                      ? t('plugin.ai:agentChat.mcpHealthy')
                      : t('plugin.ai:agentChat.mcpUnhealthy')
                  "
                />
                <span class="panel-card__name">{{ mcp.name }}</span>
                <span class="panel-card__tag">{{
                  mcp.mcp_config?.type === 'stdio_mcp' ? '#stdio' : '#http'
                }}</span>
              </div>
              <button
                type="button"
                class="panel-card__remove"
                :title="t('plugin.ai:agentChat.remove')"
                :aria-label="t('plugin.ai:agentChat.remove')"
                @click="confirmRemoveMcp(mcp.name)"
              >
                <el-icon><Delete /></el-icon>
              </button>
            </div>

            <div
              v-if="mcp.is_healthy"
              class="panel-card__body"
            >
              <button
                type="button"
                class="tools-toggle"
                @click="toggleMcpTools(mcp.name)"
              >
                <span>{{
                  t('plugin.ai:agentChat.mcpToolsCount', { count: (mcp.tools || []).length })
                }}</span>
                <el-icon :class="{ 'is-open': expandedMcps.has(mcp.name) }"><ArrowRight /></el-icon>
              </button>
              <ul
                v-if="expandedMcps.has(mcp.name)"
                class="tools-list"
              >
                <li
                  v-for="tool in mcp.tools || []"
                  :key="tool.name"
                >
                  <code>{{ tool.name }}</code>
                  <span v-if="tool.description">{{ tool.description }}</span>
                </li>
                <li v-if="!(mcp.tools || []).length">
                  <span>{{ t('plugin.ai:agentChat.mcpNoTools') }}</span>
                </li>
              </ul>
            </div>
            <p
              v-else-if="mcp.error"
              class="panel-card__error"
            >
              {{ mcp.error }}
            </p>
          </div>
        </div>
      </template>

      <!-- Tab 3: Skills -->
      <template v-else-if="activeTab === 'skill'">
        <p class="panel-desc">{{ t('plugin.ai:agentChat.skillPanelDesc') }}</p>

        <div class="panel-toolbar">
          <el-input
            v-model="skillQuery"
            clearable
            size="small"
            :prefix-icon="Search"
            :placeholder="t('plugin.ai:agentChat.skillSearchPlaceholder')"
          />
          <el-button
            v-if="hasSession"
            size="small"
            :icon="Refresh"
            :loading="workspaceSkillsLoading"
            @click="$emit('refresh-skills')"
          />
          <el-button
            type="primary"
            size="small"
            :icon="Plus"
            @click="$emit('open-skill-dialog')"
          >
            {{ t('plugin.ai:agentChat.add') }}
          </el-button>
        </div>

        <div
          v-if="!hasSession"
          class="inspector-empty-card"
        >
          <el-icon><Reading /></el-icon>
          <p>{{ t('plugin.ai:agentChat.skillNoSessionDesc') }}</p>
          <el-button
            size="small"
            type="primary"
            plain
            @click="$emit('open-skill-dialog')"
          >
            {{ t('plugin.ai:agentChat.skillManage') }}
          </el-button>
        </div>

        <div
          v-else-if="workspaceSkillsLoading && !workspaceSkills.length"
          class="panel-loading"
        >
          <el-skeleton
            :rows="3"
            animated
          />
        </div>

        <div
          v-else-if="!filteredSkills.length"
          class="inspector-empty-card"
        >
          <el-icon><Reading /></el-icon>
          <p class="empty-card__title">{{ t('plugin.ai:agentChat.skillEmptyTitle') }}</p>
          <p>{{ t('plugin.ai:agentChat.skillEmptyDesc') }}</p>
          <el-button
            size="small"
            type="primary"
            plain
            @click="$emit('open-skill-dialog')"
          >
            {{ t('plugin.ai:agentChat.skillManage') }}
          </el-button>
        </div>

        <div
          v-else
          class="resource-list"
        >
          <div
            v-for="skill in filteredSkills"
            :key="skill.name"
            class="panel-card"
          >
            <div class="panel-card__head">
              <div class="panel-card__title">
                <el-icon class="panel-card__icon"><Reading /></el-icon>
                <span class="panel-card__name">{{ skill.name }}</span>
              </div>
              <button
                type="button"
                class="panel-card__remove"
                :title="t('plugin.ai:agentChat.remove')"
                :aria-label="t('plugin.ai:agentChat.remove')"
                @click="confirmRemoveSkill(skill.name)"
              >
                <el-icon><Delete /></el-icon>
              </button>
            </div>
            <p
              v-if="skill.description"
              class="panel-card__desc"
            >
              {{ skill.description }}
            </p>
          </div>
        </div>
      </template>

      <!-- Tab 4: Workspace Files (Read-only) -->
      <template v-else>
        <p class="panel-desc">{{ t('plugin.ai:agentChat.filesPanelDesc') }}</p>

        <div
          v-if="!hasSession"
          class="inspector-empty-card"
        >
          <el-icon><FolderOpened /></el-icon>
          <p>{{ t('plugin.ai:agentChat.filesNoSession') }}</p>
        </div>

        <template v-else>
          <div class="files-bar">
            <el-button
              size="small"
              :disabled="!workspaceDir.path || workspaceDirLoading"
              :icon="Back"
              @click="goParentDir"
            >
              {{ t('plugin.ai:agentChat.filesParentDir') }}
            </el-button>
            <span
              class="files-bar__path"
              :title="workspaceDir.path || t('plugin.ai:agentChat.filesRoot')"
            >
              /{{ workspaceDir.path || '' }}
            </span>
            <el-button
              size="small"
              :icon="Refresh"
              :loading="workspaceDirLoading"
              @click="$emit('browse-dir', workspaceDir.path || '')"
            />
          </div>

          <div
            v-if="workspaceDirLoading"
            class="panel-loading"
          >
            <el-skeleton
              :rows="4"
              animated
            />
          </div>

          <div
            v-else-if="!sortedEntries.length"
            class="inspector-empty-card"
          >
            <el-icon><FolderOpened /></el-icon>
            <p>{{ t('plugin.ai:agentChat.filesEmpty') }}</p>
          </div>

          <div
            v-else
            class="file-list"
          >
            <button
              v-for="entry in sortedEntries"
              :key="entry.name"
              type="button"
              class="file-row"
              @click="handleEntryClick(entry)"
            >
              <el-icon :class="['file-row__icon', { 'is-dir': entry.is_dir }]">
                <Folder v-if="entry.is_dir" />
                <Document v-else />
              </el-icon>
              <span class="file-row__name">{{ entry.name }}</span>
              <span
                v-if="!entry.is_dir && entry.size_bytes != null"
                class="file-row__size"
              >
                {{ formatSize(entry.size_bytes) }}
              </span>
              <el-icon
                v-if="entry.is_dir"
                class="file-row__chevron"
              >
                <ArrowRight />
              </el-icon>
            </button>
          </div>
        </template>
      </template>

    </div>
  </aside>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import {
  ArrowRight,
  Back,
  ChatLineRound,
  Connection,
  DataAnalysis,
  Delete,
  Document,
  Folder,
  FolderOpened,
  Plus,
  Reading,
  Refresh,
  Search,
  WarningFilled,
} from '@element-plus/icons-vue'
import { ElMessageBox } from 'element-plus'
import { t } from '../../../i18n'
import { formatDuration, formatNumber, toolStatus } from '../../../utils/agent/format'

const props = defineProps({
  message: {
    type: Object,
    default: null,
  },
  modelCode: {
    type: String,
    default: '',
  },
  agentName: {
    type: String,
    default: '',
  },
  online: {
    type: Boolean,
    default: false,
  },
  hasSession: {
    type: Boolean,
    default: false,
  },
  currentSession: {
    type: Object,
    default: null,
  },
  permissionMode: {
    type: String,
    default: 'default',
  },
  syncIssues: {
    type: Array,
    default: () => [],
  },
  syncing: {
    type: Boolean,
    default: false,
  },
  workspaceMcps: {
    type: Array,
    default: () => [],
  },
  workspaceMcpsLoading: {
    type: Boolean,
    default: false,
  },
  workspaceSkills: {
    type: Array,
    default: () => [],
  },
  workspaceSkillsLoading: {
    type: Boolean,
    default: false,
  },
  workspaceDir: {
    type: Object,
    default: () => ({ path: '', entries: [] }),
  },
  workspaceDirLoading: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits([
  'close',
  'focus-block',
  'sync',
  'change-permission',
  'open-mcp-dialog',
  'remove-mcp',
  'refresh-mcps',
  'open-skill-dialog',
  'remove-skill',
  'refresh-skills',
  'browse-dir',
  'preview-file',
])

const activeTab = ref('trace')
const mcpQuery = ref('')
const skillQuery = ref('')
const expandedMcps = ref(new Set())

const tabs = computed(() => [
  { key: 'trace', label: t('plugin.ai:agentChat.tabTrace'), count: 0 },
  {
    key: 'mcp',
    label: t('plugin.ai:agentChat.tabMcp'),
    count: props.workspaceMcps.length,
  },
  {
    key: 'skill',
    label: t('plugin.ai:agentChat.tabSkill'),
    count: props.workspaceSkills.length,
  },
  { key: 'files', label: t('plugin.ai:agentChat.tabFiles'), count: 0 },
])

const tasks = computed(() => {
  const ctx = props.currentSession?.tasksContext
  return Array.isArray(ctx?.tasks) ? ctx.tasks : []
})

const filteredMcps = computed(() => {
  const kw = mcpQuery.value.trim().toLowerCase()
  if (!kw) {
    return props.workspaceMcps
  }
  return props.workspaceMcps.filter((item) => String(item.name).toLowerCase().includes(kw))
})

const filteredSkills = computed(() => {
  const kw = skillQuery.value.trim().toLowerCase()
  if (!kw) {
    return props.workspaceSkills
  }
  return props.workspaceSkills.filter((item) =>
    [item.name, item.description]
      .filter(Boolean)
      .some((text) => String(text).toLowerCase().includes(kw))
  )
})

const sortedEntries = computed(() => {
  const list = [...(props.workspaceDir?.entries || [])]
  return list.sort((a, b) => {
    if (Boolean(a.is_dir) !== Boolean(b.is_dir)) {
      return a.is_dir ? -1 : 1
    }
    return String(a.name).localeCompare(String(b.name))
  })
})

const toggleMcpTools = (name) => {
  const next = new Set(expandedMcps.value)
  if (next.has(name)) {
    next.delete(name)
  } else {
    next.add(name)
  }
  expandedMcps.value = next
}

const confirmRemoveMcp = async (name) => {
  try {
    await ElMessageBox.confirm(
      t('plugin.ai:agentChat.mcpRemoveConfirm', { name }),
      t('plugin.ai:agentChat.remove'),
      {
        confirmButtonText: t('plugin.ai:agentChat.confirm'),
        cancelButtonText: t('plugin.ai:agentChat.cancel'),
        type: 'warning',
      }
    )
    emit('remove-mcp', name)
  } catch {
    // 取消。
  }
}

const confirmRemoveSkill = async (name) => {
  try {
    await ElMessageBox.confirm(
      t('plugin.ai:agentChat.skillRemoveConfirm', { name }),
      t('plugin.ai:agentChat.remove'),
      {
        confirmButtonText: t('plugin.ai:agentChat.confirm'),
        cancelButtonText: t('plugin.ai:agentChat.cancel'),
        type: 'warning',
      }
    )
    emit('remove-skill', name)
  } catch {
    // 取消。
  }
}

const joinPath = (base, child) => (base ? `${base}/${child}` : child)

const goParentDir = () => {
  const cur = String(props.workspaceDir?.path || '')
  if (!cur) {
    return
  }
  const parts = cur.split('/').filter(Boolean)
  parts.pop()
  emit('browse-dir', parts.join('/'))
}

const handleEntryClick = (entry) => {
  const nextPath = joinPath(props.workspaceDir?.path || '', entry.name)
  if (entry.is_dir) {
    emit('browse-dir', nextPath)
  } else {
    emit('preview-file', nextPath)
  }
}

const formatSize = (bytes) => {
  if (bytes < 1024) {
    return `${bytes} B`
  }
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

watch(activeTab, (tab) => {
  if (!props.hasSession) {
    return
  }
  if (tab === 'mcp') {
    emit('refresh-mcps')
  } else if (tab === 'skill') {
    emit('refresh-skills')
  } else if (tab === 'files') {
    emit('browse-dir', props.workspaceDir?.path || '')
  }
})

const finishTone = computed(() => {
  if (!props.message) {
    return 'muted'
  }
  if (props.message.streaming) {
    return 'running'
  }
  if (props.message.error) {
    return 'danger'
  }
  if (props.message.finishedReason === 'interrupted') {
    return 'warning'
  }
  return 'success'
})

const finishLabel = computed(() => {
  if (!props.message) {
    return ''
  }
  if (props.message.streaming) {
    return t('plugin.ai:agentChat.replying')
  }
  if (props.message.error) {
    return t('plugin.ai:agentChat.failed')
  }
  if (props.message.finishedReason === 'interrupted') {
    return t('plugin.ai:agentChat.interrupted')
  }
  return t('plugin.ai:agentChat.completed')
})

const durationLabel = computed(() => {
  if (!props.message?.startedAt || props.message.streaming) {
    return ''
  }
  return formatDuration((props.message.finishedAt || Date.now()) - props.message.startedAt)
})

const tokenLabel = computed(() => {
  const metrics = props.message?.metrics || {}
  const total = (Number(metrics.inputTokens) || 0) + (Number(metrics.outputTokens) || 0)
  return formatNumber(total)
})

const toolCount = computed(
  () => (props.message?.blocks || []).filter((block) => block.kind === 'tool').length
)

const toolStateLabel = (state) => {
  switch (state) {
    case 'pending':
      return t('plugin.ai:agentChat.toolPending')
    case 'running':
      return t('plugin.ai:agentChat.toolRunning')
    case 'success':
      return t('plugin.ai:agentChat.toolSuccess')
    case 'error':
      return t('plugin.ai:agentChat.toolError')
    case 'denied':
      return t('plugin.ai:agentChat.toolDenied')
    case 'interrupted':
      return t('plugin.ai:agentChat.toolInterrupted')
    default:
      return ''
  }
}

const trace = computed(() => {
  const blocks = props.message?.blocks || []
  return blocks
    .filter((block) => block.kind === 'thinking' || block.kind === 'tool')
    .map((block, index) => {
      if (block.kind === 'thinking') {
        return {
          key: `thinking-${block.id}-${index}`,
          id: block.id,
          label: t('plugin.ai:agentChat.traceThinking'),
          meta: formatDuration((block.finishedAt || Date.now()) - block.startedAt),
          tone: block.finishedAt ? 'success' : 'running',
        }
      }
      const state = toolStatus(block)
      return {
        key: `tool-${block.id}-${index}`,
        id: block.id,
        label: block.name,
        meta: toolStateLabel(state),
        tone: state === 'success' ? 'success' : state === 'error' ? 'danger' : 'warning',
      }
    })
})
</script>

<style scoped>
.chat-inspector {
  display: flex;
  width: var(--chat-inspector-width);
  height: 100%;
  margin: 0;
  padding: 0;
  flex-direction: column;
  border-radius: 0;
  border-left: 1px solid var(--chat-border);
  background: var(--chat-rail);
  color: var(--chat-text);
  font-size: var(--chat-fs-sub);
  line-height: 1.5;
}

.chat-inspector__header {
  display: flex;
  flex: none;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  height: var(--chat-header-height);
  padding: 0 10px 0 16px;
  border-bottom: 1px solid var(--chat-border);
}

.chat-inspector__title {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  color: var(--chat-text);
  font-size: var(--chat-fs-sub);
  font-weight: 600;
  line-height: 1.3;
}

.chat-inspector__title .el-icon {
  color: var(--chat-muted);
  font-size: 15px;
}

.inspector-close {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  padding: 0;
  border: 1px solid transparent;
  border-radius: var(--chat-radius-sm);
  background: transparent;
  color: var(--chat-muted);
  cursor: pointer;
  outline: none;
  transition:
    background-color var(--chat-m-out) var(--chat-ease),
    color var(--chat-m-out) var(--chat-ease),
    border-color var(--chat-m-out) var(--chat-ease),
    transform var(--chat-m-press) var(--chat-ease);
}

.inspector-close:hover,
.inspector-close:focus-visible {
  background: var(--chat-fill);
  color: var(--chat-text);
}

.inspector-close:active {
  transform: scale(0.95);
}

.inspector-close:focus-visible {
  border-color: var(--chat-accent-border);
  box-shadow: 0 0 0 2px var(--chat-focus-ring);
}

.panel-icon {
  width: 16px;
  height: 16px;
}

.inspector-tabs-wrap {
  flex: none;
  padding: 10px 12px 6px;
}

.inspector-tabs {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 2px;
  padding: 3px;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-sm);
  background: var(--chat-fill);
}

.inspector-tab {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  height: 28px;
  padding: 0 4px;
  border: 0;
  border-radius: var(--chat-radius-xs);
  background: transparent;
  color: var(--chat-muted);
  font: inherit;
  font-size: var(--chat-fs-meta);
  font-weight: 500;
  line-height: 1;
  cursor: pointer;
  transition:
    background-color var(--chat-m-out) var(--chat-ease),
    color var(--chat-m-out) var(--chat-ease),
    box-shadow var(--chat-m-out) var(--chat-ease);
}

.inspector-tab:hover {
  color: var(--chat-text);
}

.inspector-tab.is-active {
  background: var(--chat-surface);
  box-shadow: var(--chat-shadow-xs), var(--chat-inner-highlight);
  color: var(--chat-text);
  font-weight: 600;
}

.inspector-tab:focus-visible {
  outline: none;
  box-shadow: 0 0 0 2px var(--chat-focus-ring);
  color: var(--chat-text);
}

.inspector-tab__badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 16px;
  height: 15px;
  padding: 0 4px;
  border-radius: var(--chat-radius-pill);
  background: var(--chat-accent-soft);
  color: var(--chat-accent);
  font-size: 10px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.chat-inspector__scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 10px 12px 18px;
}

.panel-desc {
  margin: 0 0 10px;
  color: var(--chat-muted);
  font-size: var(--chat-fs-meta);
  line-height: 1.55;
}

.panel-toolbar {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 12px;
}

.panel-loading {
  padding: 12px 4px;
}

.resource-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.panel-card {
  padding: 12px 13px;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-md);
  background: var(--chat-surface);
  box-shadow: var(--chat-inner-highlight);
  transition: border-color var(--chat-m-out) var(--chat-ease);
}

.panel-card:hover {
  border-color: var(--chat-border-strong);
}

.panel-card__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.panel-card__title {
  display: flex;
  min-width: 0;
  flex: 1;
  align-items: center;
  gap: 6px;
}

.panel-card__icon {
  color: var(--chat-muted);
  font-size: 13px;
}

.panel-card__name {
  overflow: hidden;
  color: var(--chat-text);
  font-size: var(--chat-fs-sub);
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.panel-card__tag {
  color: var(--chat-muted);
  font-family: var(--chat-mono);
  font-size: var(--chat-fs-label);
}

.panel-card__remove {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  padding: 0;
  border: 0;
  border-radius: var(--chat-radius-xs);
  background: transparent;
  color: var(--chat-muted);
  cursor: pointer;
}

.panel-card__remove:hover {
  background: var(--el-color-danger-light-9);
  color: var(--chat-danger);
}

.panel-card__remove:focus-visible {
  outline: none;
  box-shadow: 0 0 0 2px var(--chat-focus-ring);
  color: var(--chat-danger);
}

.panel-card__desc {
  margin: 6px 0 0;
  color: var(--chat-ink-secondary);
  font-size: var(--chat-fs-meta);
  line-height: 1.55;
}

.panel-card__body {
  margin-top: 8px;
}

.panel-card__error {
  margin: 6px 0 0;
  color: var(--chat-danger);
  font-size: var(--chat-fs-label);
  line-height: 1.45;
  word-break: break-word;
}

.health-dot {
  width: 7px;
  height: 7px;
  flex: none;
  border-radius: 50%;
  background: var(--chat-muted);
}

.health-dot.is-healthy {
  background: var(--chat-success);
}

.health-dot.is-unhealthy {
  background: var(--chat-danger);
}

.tools-toggle {
  display: flex;
  width: 100%;
  align-items: center;
  justify-content: space-between;
  padding: 5px 8px;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-xs);
  background: var(--chat-fill);
  color: var(--chat-muted);
  font: inherit;
  font-size: var(--chat-fs-label);
  cursor: pointer;
  transition:
    border-color var(--chat-m-out) var(--chat-ease),
    color var(--chat-m-out) var(--chat-ease);
}

.tools-toggle:hover {
  border-color: var(--chat-border-strong);
  color: var(--chat-text);
}

.tools-toggle:focus-visible {
  outline: none;
  border-color: var(--chat-accent-border);
  box-shadow: 0 0 0 2px var(--chat-focus-ring);
  color: var(--chat-text);
}

.tools-toggle .el-icon {
  transition: transform var(--chat-m-in) var(--chat-ease);
}

.tools-toggle .el-icon.is-open {
  transform: rotate(90deg);
}

.tools-list {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin: 6px 0 0;
  padding: 6px 8px;
  list-style: none;
  border-radius: var(--chat-radius-xs);
  background: var(--chat-fill);
}

.tools-list li {
  display: flex;
  flex-direction: column;
  gap: 1px;
  font-size: var(--chat-fs-label);
  line-height: 1.45;
}

.tools-list code {
  color: var(--chat-text);
  font-family: var(--chat-mono);
}

.tools-list span {
  color: var(--chat-muted);
}

.files-bar {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 10px;
}

.files-bar__path {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  padding: 4px 8px;
  border-radius: var(--chat-radius-xs);
  background: var(--chat-fill);
  color: var(--chat-muted);
  font-family: var(--chat-mono);
  font-size: var(--chat-fs-label);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.file-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.file-row {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  height: 32px;
  padding: 0 8px;
  border: 0;
  border-radius: var(--chat-radius-xs);
  background: transparent;
  color: var(--chat-text);
  font: inherit;
  font-size: var(--chat-fs-meta);
  text-align: left;
  cursor: pointer;
  transition: background-color var(--chat-m-out) var(--chat-ease);
}

.file-row:hover,
.file-row:focus-visible {
  background: var(--chat-fill);
}

.file-row:focus-visible {
  outline: none;
  box-shadow: 0 0 0 2px var(--chat-focus-ring);
}

.file-row__icon {
  flex: none;
  color: var(--chat-muted);
  font-size: 14px;
}

.file-row__icon.is-dir {
  color: var(--chat-warning);
}

.file-row__name {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.file-row__size {
  flex: none;
  color: var(--chat-muted);
  font-family: var(--chat-mono);
  font-size: var(--chat-fs-label);
  font-variant-numeric: tabular-nums;
}

.file-row__chevron {
  flex: none;
  color: var(--chat-muted);
  font-size: 11px;
}

.reply-state {
  display: flex;
  align-items: center;
  gap: 7px;
  margin: 0 2px 10px;
  color: var(--chat-muted);
  font-size: var(--chat-fs-meta);
}

.reply-state__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--chat-muted);
}

.reply-state__dot.is-success {
  background: var(--chat-success);
}

.reply-state__dot.is-danger {
  background: var(--chat-danger);
}

.reply-state__dot.is-warning {
  background: var(--chat-warning);
}

.reply-state__dot.is-running {
  background: var(--chat-accent);
}

.reply-state__model {
  margin-left: auto;
  overflow: hidden;
  font-family: var(--chat-mono);
  font-size: var(--chat-fs-label);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.metric-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.metric-tile {
  display: flex;
  min-height: 62px;
  flex-direction: column;
  justify-content: space-between;
  padding: 11px 12px;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-md);
  background: var(--chat-surface);
  box-shadow: var(--chat-inner-highlight);
}

.metric-tile__label {
  color: var(--chat-muted);
  font-size: var(--chat-fs-label);
  letter-spacing: 0.02em;
  line-height: 1.3;
}

.metric-tile__value {
  overflow: hidden;
  color: var(--chat-text);
  font-size: 16px;
  font-variant-numeric: tabular-nums;
  font-weight: 650;
  letter-spacing: -0.015em;
  line-height: 1.3;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.inspector-section {
  margin-top: 20px;
}

.inspector-section__title {
  margin: 0 0 8px;
  color: var(--chat-muted);
  font-size: var(--chat-fs-meta);
  font-weight: 600;
  line-height: 1.4;
}

.task-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.task-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 10px;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-sm);
  background: var(--chat-surface);
  font-size: var(--chat-fs-meta);
}

.task-dot {
  width: 6px;
  height: 6px;
  flex: none;
  border-radius: 50%;
  background: var(--chat-muted);
}

.task-dot.is-completed {
  background: var(--chat-success);
}

.task-dot.is-in_progress {
  background: var(--chat-accent);
}

.task-subject {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.trace {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 1px;
  padding-left: 4px;
}

.trace::before {
  position: absolute;
  top: 9px;
  bottom: 9px;
  left: 5px;
  width: 1px;
  background: var(--chat-border);
  content: '';
}

.trace-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
  height: 30px;
  padding: 0 4px 0 14px;
  border: 0;
  border-radius: var(--chat-radius-xs);
  background: transparent;
  color: var(--chat-muted);
  font: inherit;
  font-size: var(--chat-fs-meta);
  text-align: left;
  cursor: pointer;
  outline: none;
}

.trace-item:hover,
.trace-item:focus-visible {
  background: var(--chat-fill);
}

.trace-item:focus-visible {
  box-shadow: 0 0 0 2px var(--chat-focus-ring);
}

.trace-item__dot {
  position: absolute;
  left: 2px;
  width: 7px;
  height: 7px;
  border: 1px solid var(--chat-rail);
  border-radius: 50%;
  background: var(--chat-muted);
}

.trace-item__dot.is-success {
  background: var(--chat-success);
}

.trace-item__dot.is-danger {
  background: var(--chat-danger);
}

.trace-item__dot.is-warning {
  background: var(--chat-warning);
}

.trace-item__dot.is-running {
  background: var(--chat-accent);
}

.trace-item__name {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  color: var(--chat-text);
  font-family: var(--chat-mono);
  font-size: 11.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.trace-item__meta {
  flex: none;
  color: var(--chat-muted);
  font-size: var(--chat-fs-label);
}

.trace-item__go {
  flex: none;
  font-size: 10px;
  opacity: 0;
  transition:
    opacity var(--chat-m-out) var(--chat-ease),
    transform var(--chat-m-out) var(--chat-ease);
}

.trace-item:hover .trace-item__go,
.trace-item:focus-visible .trace-item__go {
  opacity: 0.75;
  transform: translateX(2px);
}

.inspector-empty {
  margin: 0;
  color: var(--chat-muted);
  font-size: var(--chat-fs-meta);
  line-height: 1.6;
}

.inspector-empty-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 9px;
  padding: 22px 16px;
  border: 1px dashed var(--chat-border-strong);
  border-radius: var(--chat-radius-md);
  color: var(--chat-muted);
  text-align: center;
}

.inspector-empty-card .el-icon {
  font-size: 18px;
  opacity: 0.7;
}

.inspector-empty-card p {
  margin: 0;
  font-size: var(--chat-fs-meta);
  line-height: 1.6;
}

.empty-card__title {
  color: var(--chat-text);
  font-weight: 600;
}

.info-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0;
}

.info-list > div {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 7px;
  border-bottom: 1px solid var(--chat-border);
}

.info-list dt {
  color: var(--chat-muted);
  font-size: var(--chat-fs-meta);
}

.info-list dd {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  max-width: 65%;
  margin: 0;
  overflow: hidden;
  color: var(--chat-text);
  font-size: var(--chat-fs-meta);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.perm-pill {
  padding: 2px 7px;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-xs);
  background: var(--chat-fill);
  color: var(--chat-text);
  font: inherit;
  font-size: var(--chat-fs-label);
  cursor: pointer;
  transition:
    border-color var(--chat-m-out) var(--chat-ease),
    color var(--chat-m-out) var(--chat-ease);
}

.perm-pill:hover,
.perm-pill:focus-visible {
  border-color: var(--chat-accent-border);
  color: var(--chat-accent);
}

.perm-pill:focus-visible {
  outline: none;
  box-shadow: 0 0 0 2px var(--chat-focus-ring);
}

.status-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--chat-muted);
}

.status-dot.is-online {
  background: var(--chat-success);
}

.inspector-error {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  padding: 9px 10px;
  border: 1px solid var(--el-color-danger-light-7);
  border-radius: var(--chat-radius-sm);
  background: var(--el-color-danger-light-9);
  color: var(--chat-danger);
  font-size: var(--chat-fs-label);
  line-height: 1.55;
}

.inspector-error .el-icon {
  flex: none;
  margin-top: 1px;
}

.sync-warning {
  padding: 10px 11px;
  border: 1px solid var(--el-color-warning-light-7);
  border-radius: var(--chat-radius-sm);
  background: var(--el-color-warning-light-9);
}

.sync-warning__head {
  display: flex;
  align-items: center;
  gap: 6px;
  color: var(--el-color-warning-dark-2);
  font-size: var(--chat-fs-meta);
  font-weight: 600;
  line-height: 1.5;
}

.sync-warning__list {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin: 7px 0 0;
  padding: 0;
  list-style: none;
}

.sync-warning__list li {
  display: flex;
  flex-direction: column;
  gap: 1px;
  color: var(--el-color-warning-dark-2);
  font-size: var(--chat-fs-label);
  line-height: 1.45;
}

.sync-warning__list code {
  font-family: var(--chat-mono);
}

.sync-warning__action {
  margin-top: 8px;
}

@media (prefers-reduced-motion: reduce) {
  .inspector-close:active,
  .trace-item:hover .trace-item__go {
    transform: none;
  }
}
</style>
