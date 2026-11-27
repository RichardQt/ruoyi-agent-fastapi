<template>
  <section
    class="reasoning-panel"
    :class="{ 'is-open': expanded }"
    :data-block-id="block.id"
  >
    <button
      type="button"
      class="reasoning-panel__header"
      :aria-expanded="expanded"
      @click="expanded = !expanded"
    >
      <el-icon :class="['reasoning-panel__chevron', { 'is-open': expanded }]"
        ><ArrowRight
      /></el-icon>
      <span class="reasoning-panel__label">{{ label }}</span>
      <span
        v-if="active"
        class="reasoning-panel__pulse"
        aria-hidden="true"
      >
        <i />
        <i />
        <i />
      </span>
      <span
        v-else-if="duration"
        class="reasoning-panel__duration"
        >{{ duration }}</span
      >
    </button>
    <div
      v-show="expanded"
      class="reasoning-panel__body"
    >
      <div class="reasoning-panel__text">{{ block.text }}</div>
    </div>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { ArrowRight } from '@element-plus/icons-vue'
import { t } from '../../../i18n'
import { formatDuration } from '../../../utils/agent/format'

const props = defineProps({
  block: {
    type: Object,
    required: true,
  },
  active: {
    type: Boolean,
    default: false,
  },
  answered: {
    type: Boolean,
    default: false,
  },
})

const expanded = ref(true)

const label = computed(() =>
  props.active ? t('plugin.ai:agentChat.thinking') : t('plugin.ai:agentChat.thought')
)

const duration = computed(() => {
  if (!props.block.finishedAt || !props.block.startedAt) {
    return ''
  }
  return t('plugin.ai:agentChat.thoughtFor', {
    duration: formatDuration(props.block.finishedAt - props.block.startedAt),
  })
})

watch(
  () => props.answered,
  (answered) => {
    if (answered) {
      expanded.value = false
    }
  },
  { immediate: true }
)
</script>

<style scoped>
.reasoning-panel {
  margin: 2px 0 14px;
  padding: 7px 13px;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-md);
  background: var(--chat-fill-subtle);
  transition: border-color var(--chat-m-out) var(--chat-ease);
}

.reasoning-panel:hover {
  border-color: var(--chat-border-strong);
}

.reasoning-panel__header {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 2px 0;
  border: 0;
  background: transparent;
  color: var(--chat-muted);
  font: inherit;
  font-size: var(--chat-fs-sub);
  text-align: left;
  cursor: pointer;
  outline: none;
  transition: color var(--chat-m-out) var(--chat-ease);
}

.reasoning-panel__header:hover,
.reasoning-panel__header:focus-visible {
  color: var(--chat-text);
}

.reasoning-panel__chevron {
  font-size: 11px;
  transition: transform var(--chat-m-in) var(--chat-ease);
}

.reasoning-panel__chevron.is-open {
  transform: rotate(90deg);
}

.reasoning-panel__label {
  font-weight: 500;
}

.reasoning-panel__duration {
  margin-left: auto;
  color: var(--chat-muted);
  font-size: var(--chat-fs-meta);
  font-variant-numeric: tabular-nums;
}

.reasoning-panel__pulse {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  margin-left: 2px;
}

.reasoning-panel__pulse i {
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: var(--chat-accent);
  animation: reasoning-pulse 1.2s ease-in-out infinite;
}

.reasoning-panel__pulse i:nth-child(2) {
  animation-delay: 0.15s;
}

.reasoning-panel__pulse i:nth-child(3) {
  animation-delay: 0.3s;
}

.reasoning-panel__body {
  overflow: hidden;
  margin-top: 7px;
  padding-top: 9px;
  border-top: 1px solid var(--chat-border);
}

.reasoning-panel__text {
  max-height: 280px;
  padding: 0 4px 4px 0;
  overflow-y: auto;
  color: var(--chat-ink-secondary);
  font-size: var(--chat-fs-sub);
  line-height: 1.72;
  white-space: pre-wrap;
  word-break: break-word;
}

@keyframes reasoning-pulse {
  0%,
  100% {
    opacity: 0.35;
    transform: translateY(0);
  }
  50% {
    opacity: 1;
    transform: translateY(-1px);
  }
}

@media (prefers-reduced-motion: reduce) {
  .reasoning-panel__pulse i {
    animation: none;
    opacity: 0.6;
  }
}
</style>
