<template>
  <section class="tool-group">
    <button
      type="button"
      class="tool-group__header"
      :aria-expanded="expanded"
      @click="expanded = !expanded"
    >
      <el-icon class="tool-group__icon"><Tools /></el-icon>
      <span class="tool-group__title">{{
        t('plugin.ai:agentChat.toolGroup', { count: tools.length })
      }}</span>
      <span :class="['tool-group__summary', 'is-' + summary.tone]">{{ summary.label }}</span>
      <span
        v-if="duration"
        class="tool-group__duration"
        >{{ duration }}</span
      >
      <el-icon :class="['tool-group__chevron', { 'is-open': expanded }]"><ArrowRight /></el-icon>
    </button>
    <div
      v-show="expanded"
      class="tool-group__body"
    >
      <ToolCallCard
        v-for="tool in tools"
        :key="tool.id"
        :tool="tool"
      />
    </div>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { ArrowRight, Tools } from '@element-plus/icons-vue'
import { t } from '../../../i18n'
import { formatDuration, toolStatus } from '../../../utils/agent/format'
import ToolCallCard from './ToolCallCard.vue'

const props = defineProps({
  tools: {
    type: Array,
    default: () => [],
  },
})

const expanded = ref(props.tools.some((tool) => toolStatus(tool) !== 'success'))

watch(
  () => props.tools.length,
  (length, previous) => {
    if (length > previous && props.tools.some((tool) => toolStatus(tool) !== 'success')) {
      expanded.value = true
    }
  }
)

const summary = computed(() => {
  const statuses = props.tools.map((tool) => toolStatus(tool))
  const failed = statuses.filter((status) => status === 'error').length
  const denied = statuses.filter((status) => status === 'denied').length
  const interrupted = statuses.filter((status) => status === 'interrupted').length
  if (statuses.some((status) => status === 'pending')) {
    return { tone: 'warning', label: t('plugin.ai:agentChat.toolAwaiting') }
  }
  if (statuses.some((status) => status === 'running')) {
    return { tone: 'running', label: t('plugin.ai:agentChat.toolRunningGroup') }
  }
  if (failed) {
    return { tone: 'danger', label: t('plugin.ai:agentChat.toolFailedCount', { count: failed }) }
  }
  if (denied || interrupted) {
    return { tone: 'warning', label: t('plugin.ai:agentChat.toolPartial') }
  }
  return { tone: 'success', label: t('plugin.ai:agentChat.toolAllOk') }
})

const duration = computed(() => {
  const starts = props.tools.map((tool) => tool.startedAt).filter(Boolean)
  const ends = props.tools.map((tool) => tool.finishedAt || tool.callFinishedAt).filter(Boolean)
  if (!starts.length || ends.length !== props.tools.length) {
    return ''
  }
  const start = Math.min(...starts)
  const end = Math.max(...ends)
  return formatDuration(end - start)
})
</script>

<style scoped>
.tool-group {
  margin: 10px 0 14px;
  padding: 8px 12px 10px;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-md);
  background: var(--chat-fill-subtle);
  transition: border-color var(--chat-m-out) var(--chat-ease);
}

.tool-group:hover {
  border-color: var(--chat-border-strong);
}

.tool-group__header {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  height: 28px;
  padding: 0 2px;
  border: 0;
  background: transparent;
  color: var(--chat-muted);
  font: inherit;
  font-size: var(--chat-fs-sub);
  text-align: left;
  cursor: pointer;
  outline: none;
}

.tool-group__header:focus-visible {
  color: var(--chat-text);
}

.tool-group__icon {
  color: var(--chat-muted);
  font-size: 13px;
}

.tool-group__title {
  color: var(--chat-text);
  font-weight: 550;
}

.tool-group__summary {
  padding: 2px 8px;
  border-radius: var(--chat-radius-pill);
  background: var(--chat-fill);
  color: var(--chat-muted);
  font-size: var(--chat-fs-label);
  font-weight: 500;
  line-height: 1.4;
}

.tool-group__summary.is-success {
  background: var(--el-color-success-light-9);
  color: var(--chat-success);
}

.tool-group__summary.is-danger {
  background: var(--el-color-danger-light-9);
  color: var(--chat-danger);
}

.tool-group__summary.is-warning {
  background: var(--el-color-warning-light-9);
  color: var(--chat-warning);
}

.tool-group__summary.is-running {
  background: var(--chat-accent-soft);
  color: var(--chat-accent);
}

.tool-group__duration {
  margin-left: auto;
  color: var(--chat-muted);
  font-size: var(--chat-fs-meta);
  font-variant-numeric: tabular-nums;
}

.tool-group__chevron {
  flex: none;
  color: var(--chat-muted);
  font-size: 11px;
  transition: transform var(--chat-m-in) var(--chat-ease);
}

.tool-group:not(:has(.tool-group__duration)) .tool-group__chevron {
  margin-left: auto;
}

.tool-group__chevron.is-open {
  transform: rotate(90deg);
}

.tool-group__body {
  position: relative;
  margin-top: 8px;
  padding-left: 12px;
}

.tool-group__body::before {
  position: absolute;
  top: 4px;
  bottom: 4px;
  left: 3px;
  width: 1px;
  background: var(--chat-border);
  content: '';
}
</style>
