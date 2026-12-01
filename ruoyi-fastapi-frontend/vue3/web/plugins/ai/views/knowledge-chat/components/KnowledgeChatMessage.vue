<template>
  <div
    class="kbc-msg"
    :class="message.role === 'user' ? 'is-user' : 'is-assistant'"
  >
    <div
      v-if="message.role === 'user'"
      class="kbc-user-bubble"
    >
      {{ message.content }}
    </div>

    <div
      v-else
      class="kbc-assistant-row"
    >
      <div class="kbc-assistant-row__avatar">
        <AgentMark
          :size="28"
          :active="message.streaming"
        />
      </div>

      <div class="kbc-assistant">
        <!-- Live stage pill with spinner + ticking elapsed timer -->
        <div
          v-if="message.streaming && statusLabel"
          class="kbc-stage-pill"
          role="status"
          aria-live="polite"
        >
          <span
            v-if="isWaitingFirstToken"
            class="kbc-stage-spinner"
            aria-hidden="true"
          />
          <span
            v-else
            class="kbc-stage-dot"
            aria-hidden="true"
          />
          <span class="kbc-stage-pill__text">{{ statusLabel }}</span>
          <span
            v-if="liveElapsedLabel"
            class="kbc-stage-pill__timer kb-tabular"
          >
            {{ liveElapsedLabel }}
          </span>
        </div>

        <!-- Collapsible reasoning block -->
        <div
          v-if="message.thinking"
          class="kbc-thinking"
          :class="{ 'is-active': message.streaming && !message.content }"
        >
          <button
            type="button"
            class="kbc-thinking__toggle"
            @click="thinkingOpen = !thinkingOpen"
          >
            <el-icon :size="13">
              <ArrowDown v-if="thinkingOpen" />
              <ArrowRight v-else />
            </el-icon>
            <span>
              {{
                message.streaming && !message.content
                  ? t('plugin.ai:thinking')
                  : t('plugin.ai:reasoningProcess')
              }}
            </span>
            <span
              v-if="message.streaming && !message.content"
              class="kbc-typing-dots is-inline"
              aria-hidden="true"
            >
              <i />
              <i />
              <i />
            </span>
          </button>
          <pre
            v-show="thinkingOpen"
            class="kbc-thinking__body"
            >{{ message.thinking }}</pre>
        </div>

        <!-- Error callout -->
        <div
          v-if="message.error"
          class="kbc-msg-error"
        >
          <el-icon><WarningFilled /></el-icon>
          <span>{{ message.error }}</span>
        </div>

        <!-- Streamed Markdown Answer with blinking caret while streaming -->
        <div
          v-if="message.content"
          class="kbc-assistant__content"
          :class="{ 'is-streaming': message.streaming }"
          @click="handleMarkdownClick"
        >
          <MarkdownBlock
            :content="renderedMarkdown"
            :final="!message.streaming"
          />
        </div>

        <!-- Animated waiting state before first token arrives -->
        <div
          v-else-if="message.streaming && !message.thinking"
          class="kbc-waiting-block"
          role="status"
          :aria-label="statusLabel"
        >
          <div
            class="kbc-typing-dots"
            aria-hidden="true"
          >
            <i />
            <i />
            <i />
          </div>
          <div
            class="kbc-streaming-skeleton"
            aria-hidden="true"
          >
            <span
              class="kbc-skel-line"
              style="width: 84%"
            />
            <span
              class="kbc-skel-line"
              style="width: 66%; animation-delay: 160ms"
            />
            <span
              class="kbc-skel-line"
              style="width: 44%; animation-delay: 320ms"
            />
          </div>
        </div>

        <!-- Inline Citation Source Chips -->
        <div
          v-if="message.citations?.length"
          class="kbc-cite-strip"
        >
          <span class="kbc-cite-strip__label">
            <el-icon :size="13"><Collection /></el-icon>
            <span>{{
              t('plugin.ai:knowledgeChat.inlineCitationsLabel', { count: message.citations.length })
            }}</span>
          </span>
          <div class="kbc-cite-strip__chips">
            <button
              v-for="cite in message.citations.slice(0, 8)"
              :key="cite.id || cite.index"
              type="button"
              class="kbc-cite-chip"
              :class="{ 'is-referenced': referencedSet.has(cite.index) }"
              @click="$emit('inspect-citation', { message, index: cite.index })"
            >
              <span class="kbc-cite-chip__idx kb-tabular">[{{ cite.index }}]</span>
              <span class="kbc-cite-chip__doc">{{
                cite.documentName || t('plugin.ai:knowledgeBase.unknownDocument')
              }}</span>
              <span
                v-if="cite.similarity !== null && cite.similarity !== undefined"
                class="kbc-cite-chip__score kb-tabular"
              >
                {{ formatScore(cite.similarity) }}
              </span>
            </button>

            <button
              v-if="message.citations.length > 8"
              type="button"
              class="kbc-cite-chip is-more"
              @click="$emit('inspect-citation', { message, index: 1 })"
            >
              +{{ message.citations.length - 8 }}
            </button>
          </div>
        </div>

        <footer
          v-if="!message.streaming"
          class="kbc-assistant__footer"
        >
          <div class="kbc-footer-actions">
            <el-button
              v-if="message.content"
              link
              size="small"
              @click="copyAnswer"
            >
              <el-icon><CopyDocument /></el-icon>
              <span>{{ t('plugin.ai:copy') }}</span>
            </el-button>

            <el-button
              v-if="isLatest"
              link
              size="small"
              @click="$emit('regenerate')"
            >
              <el-icon><RefreshRight /></el-icon>
              <span>{{ t('plugin.ai:knowledgeChat.regenerate') }}</span>
            </el-button>

            <el-button
              v-if="message.citations?.length"
              link
              type="primary"
              size="small"
              @click="$emit('inspect-citation', { message, index: 1 })"
            >
              <el-icon><Document /></el-icon>
              <span>{{
                t('plugin.ai:knowledgeChat.viewAllCitations', { count: message.citations.length })
              }}</span>
            </el-button>
          </div>

          <div class="kbc-footer-metrics kb-tabular">
            <span v-if="message.modelName">{{ message.modelName }}</span>
            <span v-if="message.elapsedMs">
              {{ t('plugin.ai:duration') }} {{ (message.elapsedMs / 1000).toFixed(1) }}s
            </span>
            <span v-if="message.usage?.total_tokens">
              {{ message.usage.total_tokens }} tokens
            </span>
          </div>
        </footer>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import {
  ArrowDown,
  ArrowRight,
  Collection,
  CopyDocument,
  Document,
  RefreshRight,
  WarningFilled,
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useI18n } from '../../../i18n'
import AgentMark from '../../agent-chat/components/AgentMark.vue'
import MarkdownBlock from '../../agent-chat/components/MarkdownBlock.vue'
import { formatScore } from '../../../utils/knowledge/format'
import {
  extractReferencedIndices,
  linkifyCitationMarkers,
  parseCitationHref,
} from '../../../utils/knowledge/citations'

const props = defineProps({
  message: { type: Object, required: true },
  isLatest: { type: Boolean, default: false },
})

const emit = defineEmits(['inspect-citation', 'regenerate'])
const { t } = useI18n()

const thinkingOpen = ref(false)
const liveElapsedMs = ref(0)
let elapsedTimer = null

function stopElapsedTimer() {
  if (elapsedTimer) {
    clearInterval(elapsedTimer)
    elapsedTimer = null
  }
}

watch(
  () => props.message.streaming,
  (isStreaming) => {
    stopElapsedTimer()
    if (isStreaming) {
      const origin = Number(props.message.createdAt) || Date.now()
      liveElapsedMs.value = Math.max(0, Date.now() - origin)
      elapsedTimer = setInterval(() => {
        liveElapsedMs.value = Math.max(0, Date.now() - origin)
      }, 100)
    } else {
      liveElapsedMs.value = 0
    }
  },
  { immediate: true }
)

onBeforeUnmount(stopElapsedTimer)

const citationCount = computed(() => props.message.citations?.length || 0)
const isWaitingFirstToken = computed(() =>
  Boolean(props.message.streaming && !props.message.content)
)
const liveElapsedLabel = computed(() => {
  if (!props.message.streaming || liveElapsedMs.value < 200) return ''
  return `${(liveElapsedMs.value / 1000).toFixed(1)}s`
})

const renderedMarkdown = computed(() =>
  linkifyCitationMarkers(props.message.content || '', citationCount.value)
)

const referencedSet = computed(
  () => new Set(extractReferencedIndices(props.message.content || '', citationCount.value))
)

const statusLabel = computed(() => {
  if (!props.message.streaming) return ''
  if (props.message.stage === 'retrieving') {
    return t('plugin.ai:knowledgeChat.stageRetrieving', {
      count: props.message.datasetCount || 1,
    })
  }
  if (props.message.stage === 'generating') {
    if (citationCount.value > 0) {
      return t('plugin.ai:knowledgeChat.stageGeneratingWithHits', {
        count: citationCount.value,
      })
    }
    return t('plugin.ai:knowledgeChat.stageGenerating')
  }
  return ''
})

function handleMarkdownClick(event) {
  const anchor = event.target?.closest?.('a')
  if (!anchor) return
  const href = anchor.getAttribute('href') || ''
  const citeIndex = parseCitationHref(href)
  if (citeIndex !== null) {
    event.preventDefault()
    emit('inspect-citation', { message: props.message, index: citeIndex })
  }
}

async function copyAnswer() {
  try {
    await navigator.clipboard.writeText(props.message.content || '')
    ElMessage.success(t('plugin.ai:copied'))
  } catch {
    ElMessage.error(t('plugin.ai:copyFailed'))
  }
}
</script>

<style scoped>
.kbc-msg {
  display: flex;
  flex-direction: column;
  width: 100%;
}

.kbc-msg.is-user {
  align-items: flex-end;
}

.kbc-user-bubble {
  max-width: min(76%, 640px);
  padding: 11px 16px;
  border-radius: 16px 16px 4px 16px;
  background: var(--chat-user-bubble);
  border: 1px solid var(--chat-user-bubble-border);
  color: var(--chat-text);
  font-size: 14.5px;
  line-height: 1.62;
  white-space: pre-wrap;
  word-break: break-word;
}

.kbc-assistant-row {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  width: 100%;
}

.kbc-assistant-row__avatar {
  flex: none;
  padding-top: 2px;
}

.kbc-assistant {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.kbc-stage-pill {
  align-self: flex-start;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 5px 12px;
  border-radius: var(--kb-radius-pill);
  background: var(--kb-accent-soft);
  border: 1px solid var(--kb-accent-border);
  color: var(--kb-accent);
  font-size: 12.5px;
  font-weight: 500;
}

.kbc-stage-spinner {
  width: 13px;
  height: 13px;
  border-radius: 50%;
  border: 2px solid color-mix(in srgb, var(--kb-accent) 24%, transparent);
  border-top-color: var(--kb-accent);
  flex-shrink: 0;
  animation: kbc-spin 0.8s linear infinite;
}

.kbc-stage-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--kb-accent);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--kb-accent) 18%, transparent);
  flex-shrink: 0;
  animation: kbc-pulse 1.2s ease-in-out infinite;
}

.kbc-stage-pill__timer {
  padding-left: 6px;
  border-left: 1px solid color-mix(in srgb, var(--kb-accent) 26%, transparent);
  font-size: 11.5px;
  opacity: 0.85;
}

.kbc-waiting-block {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 4px 0 2px;
}

.kbc-typing-dots {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 16px;
}

.kbc-typing-dots.is-inline {
  margin-left: 4px;
  height: 12px;
}

.kbc-typing-dots i {
  display: block;
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--kb-accent);
  animation: kbc-typing-wave 1.3s ease-in-out infinite both;
}

.kbc-typing-dots i:nth-child(2) {
  animation-delay: 0.16s;
}

.kbc-typing-dots i:nth-child(3) {
  animation-delay: 0.32s;
}

.kbc-streaming-skeleton {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.kbc-skel-line {
  display: block;
  height: 12px;
  border-radius: 6px;
  background: linear-gradient(
    90deg,
    var(--kb-fill) 0%,
    color-mix(in srgb, var(--kb-accent) 14%, var(--kb-fill)) 45%,
    var(--kb-fill) 90%
  );
  background-size: 220% 100%;
  animation: kbc-shimmer 1.55s ease-in-out infinite;
}

.kbc-thinking {
  border: 1px solid var(--kb-border);
  border-radius: var(--kb-radius-sm);
  background: var(--kb-fill-subtle);
  overflow: hidden;
  transition: border-color 160ms var(--kb-ease);
}

.kbc-thinking.is-active {
  border-color: var(--kb-accent-border);
}

.kbc-thinking__toggle {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 7px 11px;
  border: none;
  background: transparent;
  color: var(--kb-muted);
  font-size: 12.5px;
  font-weight: 500;
  cursor: pointer;
}

.kbc-thinking__body {
  margin: 0;
  padding: 0 12px 10px;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: inherit;
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--kb-muted);
  max-height: 220px;
  overflow-y: auto;
}

.kbc-msg-error {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 12px;
  border-radius: var(--kb-radius-sm);
  background: var(--kb-danger-soft);
  border: 1px solid color-mix(in srgb, var(--kb-danger) 30%, var(--kb-border));
  color: var(--kb-danger);
  font-size: 13px;
}

.kbc-assistant__content {
  min-width: 0;
}

/* Blinking streaming caret while tokens are flowing */
.kbc-assistant__content.is-streaming :deep(p:last-child)::after,
.kbc-assistant__content.is-streaming :deep(li:last-child)::after {
  display: inline-block;
  width: 2px;
  height: 1em;
  margin-left: 3px;
  border-radius: 1px;
  background: var(--kb-accent);
  content: '';
  vertical-align: -0.14em;
  animation: kbc-caret 0.95s step-end infinite;
}

/* Style clickable inline citation links [1](#kb-cite-1) as crisp interactive pills */
.kbc-assistant__content :deep(a[href^='#kb-cite-']) {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  margin: 0 2px;
  border-radius: 999px;
  border: 1px solid var(--kb-accent-border);
  background: var(--kb-accent-soft);
  color: var(--kb-accent);
  font-size: 11px;
  font-weight: 600;
  line-height: 1;
  vertical-align: super;
  background-image: none;
  font-variant-numeric: tabular-nums;
  transition:
    background-color 140ms var(--kb-ease),
    color 140ms var(--kb-ease);
}

.kbc-assistant__content :deep(a[href^='#kb-cite-']:hover) {
  background: var(--kb-accent);
  color: #ffffff;
}

.kbc-cite-strip {
  display: flex;
  flex-direction: column;
  gap: 7px;
  padding: 10px 12px;
  border-radius: var(--kb-radius-sm);
  border: 1px solid var(--kb-border);
  background: var(--kb-fill-subtle);
}

.kbc-cite-strip__label {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  font-weight: 600;
  color: var(--kb-muted);
}

.kbc-cite-strip__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.kbc-cite-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  max-width: 240px;
  padding: 4px 9px;
  border-radius: var(--kb-radius-xs);
  border: 1px solid var(--kb-border-strong);
  background: var(--kb-surface);
  color: var(--kb-ink-secondary);
  font-size: 12px;
  cursor: pointer;
  transition:
    border-color 140ms var(--kb-ease),
    background-color 140ms var(--kb-ease);
}

.kbc-cite-chip:hover {
  border-color: var(--kb-accent);
  background: var(--kb-accent-soft);
}

.kbc-cite-chip.is-referenced {
  border-color: var(--kb-accent-border);
  background: var(--kb-accent-soft);
}

.kbc-cite-chip__idx {
  font-weight: 700;
  color: var(--kb-accent);
  flex-shrink: 0;
}

.kbc-cite-chip__doc {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kbc-cite-chip__score {
  font-size: 11px;
  color: var(--kb-muted);
  flex-shrink: 0;
}

.kbc-assistant__footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  padding-top: 2px;
}

.kbc-footer-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.kbc-footer-metrics {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 11.5px;
  color: var(--kb-muted);
}

@keyframes kbc-spin {
  to {
    transform: rotate(360deg);
  }
}

@keyframes kbc-pulse {
  0%,
  100% {
    opacity: 0.4;
    transform: scale(0.9);
  }
  50% {
    opacity: 1;
    transform: scale(1.05);
  }
}

@keyframes kbc-typing-wave {
  0%,
  80%,
  100% {
    opacity: 0.3;
    transform: translateY(0);
  }
  40% {
    opacity: 1;
    transform: translateY(-3px);
  }
}

@keyframes kbc-shimmer {
  0% {
    background-position: 100% 50%;
  }
  100% {
    background-position: -100% 50%;
  }
}

@keyframes kbc-caret {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .kbc-stage-spinner,
  .kbc-stage-dot,
  .kbc-typing-dots i,
  .kbc-skel-line,
  .kbc-assistant__content.is-streaming :deep(p:last-child)::after,
  .kbc-assistant__content.is-streaming :deep(li:last-child)::after {
    animation: none;
  }
}
</style>
