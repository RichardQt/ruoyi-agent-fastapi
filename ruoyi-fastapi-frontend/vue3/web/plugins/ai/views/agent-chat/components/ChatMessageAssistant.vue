<template>
  <article
    class="assistant-message"
    :aria-label="name"
  >
    <div class="assistant-message__avatar">
      <AgentMark
        :size="30"
        :active="message.streaming"
      />
    </div>

    <div class="assistant-message__main">
      <div class="assistant-message__blocks">
        <template
          v-for="item in renderItems"
          :key="item.key"
        >
          <ReasoningPanel
            v-if="item.type === 'thinking'"
            :block="item.block"
            :active="message.streaming && !item.block.finishedAt"
            :answered="hasTextAfter(item.block)"
          />
          <ToolCallGroup
            v-else-if="item.type === 'tools'"
            :tools="item.tools"
          />
          <div
            v-else-if="item.type === 'text'"
            :class="[
              'assistant-message__text',
              { 'is-streaming': isLastTextStreaming(item.block) },
            ]"
            :data-block-id="item.block.id"
          >
            <MarkdownBlock
              :content="item.block.text"
              :final="Boolean(item.block.finishedAt) || !message.streaming"
            />
          </div>
        </template>

        <div
          v-if="showTyping"
          class="typing"
          role="status"
          :aria-label="t('plugin.ai:agentChat.thinking')"
        >
          <span />
          <span />
          <span />
        </div>
      </div>

      <div
        v-if="message.error"
        class="assistant-message__error"
      >
        <el-icon><WarningFilled /></el-icon>
        <span>{{ message.error }}</span>
      </div>

      <footer
        v-if="message.streaming && !showTyping"
        class="assistant-message__meta is-live"
      >
        <span class="live-pulse"><i /></span>
        {{ t('plugin.ai:agentChat.replying') }}
      </footer>
      <footer
        v-else-if="hasVisibleContent"
        class="assistant-message__meta"
      >
        <span class="assistant-message__name">{{ name }}</span>
        <span
          v-if="timeLabel"
          class="assistant-message__sep"
          >·</span
        >
        <span v-if="timeLabel">{{ timeLabel }}</span>
        <template v-if="message.finishedReason === 'interrupted'">
          <span class="assistant-message__sep">·</span>
          <span class="assistant-message__stopped">{{ t('plugin.ai:agentChat.interrupted') }}</span>
        </template>
        <span
          v-if="durationLabel || tokensLabel"
          class="assistant-message__telemetry"
        >
          <template v-if="durationLabel">
            <span class="assistant-message__sep">·</span>
            <span>{{ durationLabel }}</span>
          </template>
          <template v-if="tokensLabel">
            <span class="assistant-message__sep">·</span>
            <span>{{ tokensLabel }}</span>
          </template>
        </span>
        <button
          v-if="plainText"
          type="button"
          :class="['assistant-message__copy', { 'is-copied': copied }]"
          :title="t('plugin.ai:agentChat.copyMessage')"
          :aria-label="t('plugin.ai:agentChat.copyMessage')"
          @click="copyReply"
        >
          <el-icon>
            <Check v-if="copied" />
            <CopyDocument v-else />
          </el-icon>
        </button>
      </footer>
    </div>
  </article>
</template>

<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import dayjs from 'dayjs'
import { ElMessage } from 'element-plus'
import { Check, CopyDocument, WarningFilled } from '@element-plus/icons-vue'
import { t } from '../../../i18n'
import { formatDuration, formatNumber, toTimestamp } from '../../../utils/agent/format'
import AgentMark from './AgentMark.vue'
import MarkdownBlock from './MarkdownBlock.vue'
import ReasoningPanel from './ReasoningPanel.vue'
import ToolCallGroup from './ToolCallGroup.vue'

const props = defineProps({
  message: {
    type: Object,
    required: true,
  },
  agentName: {
    type: String,
    default: '',
  },
})

const name = computed(() => props.message.name || props.agentName)

const renderItems = computed(() => {
  const items = []
  let group = null
  for (const block of props.message.blocks || []) {
    if (!block || block.kind === 'hint') {
      continue
    }
    if (block.kind === 'tool') {
      if (!group) {
        group = { type: 'tools', tools: [], key: `tools-${block.id}` }
        items.push(group)
      }
      group.tools.push(block)
      continue
    }
    group = null
    if (block.kind === 'thinking' && block.text) {
      items.push({ type: 'thinking', block, key: `thinking-${block.id}` })
    } else if (block.kind === 'text' && block.text) {
      items.push({ type: 'text', block, key: `text-${block.id}` })
    }
  }
  return items
})

const textBlocks = computed(() =>
  (props.message.blocks || []).filter((block) => block.kind === 'text' && block.text)
)

const plainText = computed(() => textBlocks.value.map((block) => block.text).join('\n\n'))

const hasVisibleContent = computed(
  () => renderItems.value.length > 0 || Boolean(plainText.value) || Boolean(props.message.error)
)

const showTyping = computed(
  () => props.message.streaming && renderItems.value.length === 0 && !props.message.error
)

const lastTextBlock = computed(() => textBlocks.value[textBlocks.value.length - 1] || null)

const isLastTextStreaming = (block) =>
  props.message.streaming &&
  !block.finishedAt &&
  lastTextBlock.value &&
  block.id === lastTextBlock.value.id

const hasTextAfter = (block) => {
  const blocks = props.message.blocks || []
  const index = blocks.indexOf(block)
  if (index === -1) {
    return false
  }
  return blocks.slice(index + 1).some((item) => item.kind === 'text' && item.text)
}

const timeLabel = computed(() => {
  const timestamp = toTimestamp(props.message.createdAt)
  return timestamp ? dayjs(timestamp).format('HH:mm') : ''
})

const durationLabel = computed(() => {
  if (props.message.streaming || !props.message.startedAt) {
    return ''
  }
  const end = props.message.finishedAt || Date.now()
  return formatDuration(end - props.message.startedAt)
})

const tokensLabel = computed(() => {
  const metrics = props.message.metrics || {}
  const total = (Number(metrics.inputTokens) || 0) + (Number(metrics.outputTokens) || 0)
  if (!total) {
    return ''
  }
  return t('plugin.ai:agentChat.tokensCount', { count: formatNumber(total) })
})

const copied = ref(false)
let copiedTimer = null

const copyReply = async () => {
  if (!plainText.value) {
    return
  }
  try {
    await navigator.clipboard.writeText(plainText.value)
    copied.value = true
    if (copiedTimer) {
      clearTimeout(copiedTimer)
    }
    copiedTimer = setTimeout(() => {
      copied.value = false
      copiedTimer = null
    }, 1800)
    ElMessage.success(t('plugin.ai:agentChat.copied'))
  } catch {
    ElMessage.error(t('plugin.ai:agentChat.copyFailed'))
  }
}

onBeforeUnmount(() => {
  if (copiedTimer) {
    clearTimeout(copiedTimer)
  }
})
</script>

<style scoped>
.assistant-message {
  display: flex;
  gap: 12px;
  margin: 2px 0 28px;
}

.assistant-message__avatar {
  flex: none;
  padding-top: 1px;
}

.assistant-message__main {
  min-width: 0;
  flex: 1;
}

.assistant-message__blocks {
  min-height: 24px;
}

.assistant-message__text {
  margin: 0 0 10px;
}

.assistant-message__text:last-child {
  margin-bottom: 0;
}

.assistant-message__text.is-streaming :deep(p:last-child)::after,
.assistant-message__text.is-streaming :deep(li:last-child)::after {
  display: inline-block;
  width: 2px;
  height: 1em;
  margin-left: 2px;
  border-radius: 1px;
  background: var(--chat-accent);
  content: '';
  vertical-align: -0.14em;
  animation: chat-caret 1s step-end infinite;
}

.assistant-message__error {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-top: 10px;
  padding: 9px 12px;
  border: 1px solid var(--el-color-danger-light-7);
  border-radius: var(--chat-radius-sm);
  background: var(--el-color-danger-light-9);
  color: var(--chat-danger);
  font-size: var(--chat-fs-meta);
  line-height: 1.55;
}

.assistant-message__error .el-icon {
  flex: none;
  margin-top: 2px;
  font-size: 13px;
}

.assistant-message__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-top: 10px;
  color: var(--chat-muted);
  font-size: var(--chat-fs-meta);
  font-variant-numeric: tabular-nums;
}

.assistant-message__name {
  color: var(--chat-muted);
  font-weight: 550;
}

.assistant-message__sep {
  opacity: 0.45;
}

.assistant-message__stopped {
  color: var(--chat-warning);
}

.assistant-message__telemetry {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  opacity: 0;
  transition: opacity var(--chat-m-out) var(--chat-ease);
}

.assistant-message:hover .assistant-message__telemetry,
.assistant-message:focus-within .assistant-message__telemetry {
  opacity: 0.85;
  transition-duration: var(--chat-m-in);
}

.assistant-message__copy {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  margin-left: 2px;
  padding: 0;
  border: 0;
  border-radius: var(--chat-radius-xs);
  background: transparent;
  color: var(--chat-muted);
  cursor: pointer;
  opacity: 0;
  outline: none;
  transition:
    opacity var(--chat-m-out) var(--chat-ease),
    background-color var(--chat-m-out) var(--chat-ease),
    color var(--chat-m-out) var(--chat-ease);
}

.assistant-message:hover .assistant-message__copy,
.assistant-message__copy:focus-visible {
  opacity: 1;
}

.assistant-message__copy:hover {
  background: var(--chat-fill);
  color: var(--chat-text);
}

.assistant-message__copy.is-copied {
  opacity: 1;
  color: var(--chat-success);
}

.assistant-message__meta.is-live {
  color: var(--chat-muted);
}

.live-pulse {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 10px;
  height: 10px;
}

.live-pulse i {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--chat-accent);
  animation: live-pulse 1.4s ease-in-out infinite;
}

.typing {
  display: flex;
  align-items: center;
  gap: 4px;
  height: 24px;
  padding: 2px 0;
}

.typing span {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--chat-muted);
  animation: typing-wave 1.4s ease-in-out infinite both;
}

.typing span:nth-child(2) {
  animation-delay: 0.16s;
}

.typing span:nth-child(3) {
  animation-delay: 0.32s;
}

@keyframes typing-wave {
  0%,
  80%,
  100% {
    opacity: 0.35;
    transform: translateY(0);
  }
  40% {
    opacity: 1;
    transform: translateY(-2px);
  }
}

@keyframes live-pulse {
  0%,
  100% {
    opacity: 0.45;
    transform: scale(0.9);
  }
  50% {
    opacity: 1;
    transform: scale(1);
  }
}

@keyframes chat-caret {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0;
  }
}

@media (hover: none) {
  .assistant-message__telemetry {
    opacity: 0.72;
  }

  .assistant-message__copy {
    opacity: 1;
  }
}

@media (prefers-reduced-motion: reduce) {
  .assistant-message__text.is-streaming :deep(p:last-child)::after,
  .assistant-message__text.is-streaming :deep(li:last-child)::after,
  .live-pulse i,
  .typing span {
    animation: none;
  }
}

@media (max-width: 767px) {
  .assistant-message {
    gap: 10px;
    margin-bottom: 24px;
  }
}
</style>
