<template>
  <article
    class="tool-card"
    :class="['is-' + state]"
    :data-block-id="tool.id"
  >
    <button
      type="button"
      class="tool-card__header"
      :aria-expanded="expanded"
      @click="expanded = !expanded"
    >
      <span :class="['tool-card__dot', 'is-' + state]" />
      <span class="tool-card__name">{{ tool.name || t('plugin.ai:agentChat.unknownTool') }}</span>
      <span class="tool-card__status">{{ statusLabel }}</span>
      <span
        v-if="duration"
        class="tool-card__duration"
        >{{ duration }}</span
      >
      <el-icon :class="['tool-card__chevron', { 'is-open': expanded }]"><ArrowRight /></el-icon>
    </button>

    <div
      v-show="expanded"
      class="tool-card__body"
    >
      <div class="tool-card__section">
        <div class="tool-card__section-head">
          <span>{{ t('plugin.ai:agentChat.arguments') }}</span>
          <button
            v-if="argumentsText"
            type="button"
            class="tool-card__copy"
            :aria-label="t('plugin.ai:agentChat.copy')"
            @click.stop="copy(argumentsText)"
          >
            <el-icon><CopyDocument /></el-icon>
          </button>
        </div>
        <pre class="tool-card__pre">{{
          argumentsText || t('plugin.ai:agentChat.noArguments')
        }}</pre>
      </div>

      <div
        v-if="tool.resultState || tool.awaiting"
        class="tool-card__section"
      >
        <div class="tool-card__section-head">
          <span>{{ t('plugin.ai:agentChat.result') }}</span>
          <button
            v-if="resultText"
            type="button"
            class="tool-card__copy"
            :aria-label="t('plugin.ai:agentChat.copy')"
            @click.stop="copy(resultText)"
          >
            <el-icon><CopyDocument /></el-icon>
          </button>
        </div>
        <pre
          v-if="resultText"
          class="tool-card__pre is-result"
          >{{ resultDisplay }}</pre>
        <button
          v-if="resultText.length > MAX_RESULT_CHARS"
          type="button"
          class="tool-card__more"
          @click="fullResult = !fullResult"
        >
          {{ fullResult ? t('plugin.ai:agentChat.showLess') : t('plugin.ai:agentChat.showMore') }}
        </button>
        <span
          v-if="!resultText"
          class="tool-card__muted"
          >{{ t('plugin.ai:agentChat.toolRunningHint') }}</span
        >
      </div>
    </div>
  </article>
</template>

<script setup>
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { ArrowRight, CopyDocument } from '@element-plus/icons-vue'
import { t } from '../../../i18n'
import { formatDuration, prettyJson, resultToText, toolStatus } from '../../../utils/agent/format'

const MAX_RESULT_CHARS = 8000

const props = defineProps({
  tool: {
    type: Object,
    required: true,
  },
})

const state = computed(() => toolStatus(props.tool))
const expanded = ref(state.value !== 'success')
const fullResult = ref(false)

const statusLabel = computed(
  () =>
    ({
      pending: t('plugin.ai:agentChat.toolPending'),
      running: t('plugin.ai:agentChat.toolRunning'),
      success: t('plugin.ai:agentChat.toolSuccess'),
      error: t('plugin.ai:agentChat.toolError'),
      denied: t('plugin.ai:agentChat.toolDenied'),
      interrupted: t('plugin.ai:agentChat.toolInterrupted'),
    })[state.value] || ''
)

const duration = computed(() => {
  const end = props.tool.finishedAt || props.tool.callFinishedAt
  if (!end || !props.tool.startedAt) {
    return ''
  }
  return formatDuration(end - props.tool.startedAt)
})

const argumentsText = computed(() => prettyJson(props.tool.input || ''))
const resultText = computed(() => resultToText(props.tool.resultText))
const resultDisplay = computed(() => {
  if (fullResult.value || resultText.value.length <= MAX_RESULT_CHARS) {
    return resultText.value
  }
  return resultText.value.slice(0, MAX_RESULT_CHARS)
})

const copy = async (text) => {
  if (!text) {
    return
  }
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success(t('plugin.ai:agentChat.copied'))
  } catch {
    ElMessage.error(t('plugin.ai:agentChat.copyFailed'))
  }
}
</script>

<style scoped>
.tool-card {
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-sm);
  background: var(--chat-surface);
  overflow: hidden;
  transition: border-color var(--chat-m-out) var(--chat-ease);
}

.tool-card:hover {
  border-color: var(--chat-border-strong);
}

.tool-card + .tool-card {
  margin-top: 6px;
}

.tool-card__header {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  height: 36px;
  padding: 0 11px;
  border: 0;
  background: transparent;
  color: var(--chat-text);
  font: inherit;
  cursor: pointer;
  outline: none;
  text-align: left;
  transition: background-color var(--chat-m-out) var(--chat-ease);
}

.tool-card__header:hover,
.tool-card__header:focus-visible {
  background: var(--chat-fill);
}

.tool-card__dot {
  width: 6px;
  height: 6px;
  flex: none;
  border-radius: 50%;
  background: var(--chat-muted);
}

.tool-card__dot.is-running {
  background: var(--chat-accent);
  animation: tool-pulse 1.4s ease-in-out infinite;
}

.tool-card__dot.is-success {
  background: var(--chat-success);
}

.tool-card__dot.is-error {
  background: var(--chat-danger);
}

.tool-card__dot.is-denied,
.tool-card__dot.is-interrupted {
  background: var(--chat-warning);
}

.tool-card__name {
  min-width: 0;
  overflow: hidden;
  font-family: var(--chat-mono);
  font-size: var(--chat-fs-meta);
  font-weight: 550;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tool-card__status {
  color: var(--chat-muted);
  font-size: var(--chat-fs-label);
  white-space: nowrap;
}

.tool-card__duration {
  margin-left: auto;
  color: var(--chat-muted);
  font-size: var(--chat-fs-label);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.tool-card__chevron {
  flex: none;
  margin-left: 2px;
  color: var(--chat-muted);
  font-size: 11px;
  transition: transform var(--chat-m-in) var(--chat-ease);
}

.tool-card:not(:has(.tool-card__duration)) .tool-card__chevron {
  margin-left: auto;
}

.tool-card__chevron.is-open {
  transform: rotate(90deg);
}

.tool-card__body {
  padding: 6px 11px 11px;
  border-top: 1px solid var(--chat-border);
}

.tool-card__section + .tool-card__section {
  margin-top: 10px;
}

.tool-card__section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 24px;
  color: var(--chat-muted);
  font-size: var(--chat-fs-label);
  font-weight: 500;
  letter-spacing: 0.02em;
}

.tool-card__copy {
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
  outline: none;
  transition:
    background-color var(--chat-m-out) var(--chat-ease),
    color var(--chat-m-out) var(--chat-ease);
}

.tool-card__copy:hover,
.tool-card__copy:focus-visible {
  background: var(--chat-fill);
  color: var(--chat-text);
}

.tool-card__pre {
  max-height: 240px;
  margin: 0;
  padding: 9px 11px;
  overflow: auto;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-xs);
  background: var(--chat-code-bg);
  color: var(--chat-text);
  font-family: var(--chat-mono);
  font-size: var(--chat-fs-meta);
  line-height: 1.62;
  white-space: pre-wrap;
  word-break: break-word;
}

.tool-card__pre.is-result {
  color: var(--chat-ink-secondary);
}

.tool-card__muted {
  color: var(--chat-muted);
  font-size: var(--chat-fs-meta);
}

.tool-card__more {
  margin-top: 6px;
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--chat-accent);
  font: inherit;
  font-size: var(--chat-fs-meta);
  cursor: pointer;
}

.tool-card__more:hover {
  text-decoration: underline;
  text-underline-offset: 2px;
}

@keyframes tool-pulse {
  0%,
  100% {
    box-shadow: 0 0 0 0 color-mix(in srgb, var(--chat-accent) 0%, transparent);
  }
  50% {
    box-shadow: 0 0 0 3px color-mix(in srgb, var(--chat-accent) 18%, transparent);
  }
}

@media (prefers-reduced-motion: reduce) {
  .tool-card__dot.is-running {
    animation: none;
  }
}
</style>
