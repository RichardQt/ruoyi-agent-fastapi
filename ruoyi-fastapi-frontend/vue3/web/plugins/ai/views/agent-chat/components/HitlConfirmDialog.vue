<template>
  <el-dialog
    :model-value="modelValue"
    class="hitl-dialog agent-chat-dialog agent-chat-theme"
    width="560px"
    align-center
    append-to-body
    :show-close="!busy"
    :close-on-click-modal="false"
    :close-on-press-escape="!busy"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <template #header>
      <div class="hitl-dialog__title">
        <span class="hitl-dialog__icon">
          <el-icon><WarningFilled /></el-icon>
        </span>
        <div>
          <h2>{{ t('plugin.ai:agentChat.confirmTitle') }}</h2>
          <p>{{ t('plugin.ai:agentChat.confirmSubtitle') }}</p>
        </div>
      </div>
    </template>

    <div class="hitl-dialog__list">
      <article
        v-for="item in items"
        :key="item.toolCall.id"
        class="hitl-tool"
      >
        <div class="hitl-tool__head">
          <span class="hitl-tool__name">{{ item.toolCall.name }}</span>
          <div class="hitl-tool__decision">
            <button
              type="button"
              :class="['hitl-choice', { 'is-active': item.confirmed }]"
              @click="item.confirmed = true"
            >
              {{ t('plugin.ai:agentChat.approve') }}
            </button>
            <button
              type="button"
              :class="['hitl-choice', 'is-deny', { 'is-active': !item.confirmed }]"
              @click="item.confirmed = false"
            >
              {{ t('plugin.ai:agentChat.deny') }}
            </button>
          </div>
        </div>
        <pre class="hitl-tool__args">{{
          prettyInput(item.toolCall.input) || t('plugin.ai:agentChat.noArguments')
        }}</pre>
      </article>
      <p
        v-if="!items.length"
        class="hitl-dialog__empty"
      >
        {{ t('plugin.ai:agentChat.confirmEmpty') }}
      </p>
    </div>

    <template #footer>
      <div class="hitl-dialog__footer">
        <div class="hitl-dialog__bulk">
          <button
            type="button"
            class="hitl-bulk-link"
            @click="setAll(true)"
          >
            {{ t('plugin.ai:agentChat.approveAll') }}
          </button>
          <span class="hitl-dialog__sep">·</span>
          <button
            type="button"
            class="hitl-bulk-link is-deny"
            @click="setAll(false)"
          >
            {{ t('plugin.ai:agentChat.denyAll') }}
          </button>
        </div>
        <div class="hitl-dialog__actions">
          <el-button
            :disabled="busy"
            @click="$emit('update:modelValue', false)"
          >
            {{ t('plugin.ai:agentChat.cancel') }}
          </el-button>
          <el-button
            type="primary"
            :loading="busy"
            @click="submit"
          >
            {{ t('plugin.ai:agentChat.submitDecision') }}
          </el-button>
        </div>
      </div>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, watch } from 'vue'
import { WarningFilled } from '@element-plus/icons-vue'
import { t } from '../../../i18n'
import { prettyJson } from '../../../utils/agent/format'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
  pending: {
    type: Object,
    default: null,
  },
  busy: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits(['update:modelValue', 'submit'])
const items = ref([])

const reset = () => {
  items.value = (props.pending?.toolCalls || []).map((toolCall) => ({
    toolCall,
    confirmed: true,
  }))
}

watch(
  () => [props.modelValue, props.pending?.replyId],
  ([visible]) => {
    if (visible) {
      reset()
    }
  },
  { immediate: true }
)

const prettyInput = (input) =>
  prettyJson(typeof input === 'string' ? input : input ? JSON.stringify(input) : '')

const setAll = (confirmed) => {
  items.value.forEach((item) => {
    item.confirmed = confirmed
  })
}

const submit = () => {
  if (props.busy || !items.value.length) {
    return
  }
  emit(
    'submit',
    items.value.map((item) => ({ confirmed: item.confirmed, toolCall: item.toolCall }))
  )
}
</script>

<style scoped>
:global(.hitl-dialog .el-dialog__header) {
  padding: 20px 24px 14px;
  margin-right: 0;
}

:global(.hitl-dialog .el-dialog__body) {
  padding: 16px 24px 12px;
}

:global(.hitl-dialog .el-dialog__footer) {
  padding: 14px 24px 18px;
}

.hitl-dialog__title {
  display: flex;
  gap: 12px;
  align-items: flex-start;
}

.hitl-dialog__icon {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border-radius: var(--chat-radius-sm);
  background: var(--el-color-warning-light-9);
  color: var(--chat-warning);
}

.hitl-dialog__title h2 {
  margin: 0;
  color: var(--chat-text);
  font-size: var(--chat-fs-title);
  font-weight: 650;
  letter-spacing: -0.015em;
}

.hitl-dialog__title p {
  margin: 3px 0 0;
  color: var(--chat-muted);
  font-size: var(--chat-fs-meta);
  line-height: 1.5;
}

.hitl-dialog__list {
  display: flex;
  max-height: min(48vh, 420px);
  flex-direction: column;
  gap: 8px;
  overflow-y: auto;
  padding: 2px;
}

.hitl-tool {
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-md);
  background: var(--chat-canvas);
}

.hitl-tool__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 12px 0;
}

.hitl-tool__name {
  font-family: var(--chat-mono);
  font-size: var(--chat-fs-meta);
  font-weight: 600;
  color: var(--chat-text);
}

.hitl-tool__decision {
  display: inline-flex;
  padding: 2px;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-sm);
  background: var(--chat-fill);
}

.hitl-choice {
  height: 24px;
  padding: 0 10px;
  border: 0;
  border-radius: var(--chat-radius-xs);
  background: transparent;
  color: var(--chat-muted);
  font: inherit;
  font-size: var(--chat-fs-label);
  cursor: pointer;
  outline: none;
  transition:
    background-color var(--chat-m-out) var(--chat-ease),
    color var(--chat-m-out) var(--chat-ease);
}

.hitl-choice.is-active {
  background: var(--chat-surface);
  color: var(--chat-accent);
  box-shadow: var(--chat-shadow-xs);
}

.hitl-choice.is-deny.is-active {
  color: var(--chat-danger);
}

.hitl-tool__args {
  max-height: 140px;
  margin: 8px 12px 10px;
  padding: 9px 11px;
  overflow: auto;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-xs);
  background: var(--chat-code-bg);
  color: var(--chat-ink-secondary);
  font-family: var(--chat-mono);
  font-size: var(--chat-fs-meta);
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}

.hitl-dialog__empty {
  margin: 6px 0 10px;
  color: var(--chat-muted);
  font-size: 12.5px;
}

.hitl-dialog__footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.hitl-dialog__bulk {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  color: var(--chat-muted);
}

.hitl-bulk-link {
  padding: 2px 0;
  border: 0;
  background: transparent;
  color: var(--chat-muted);
  font: inherit;
  font-size: 11.5px;
  cursor: pointer;
}

.hitl-bulk-link:hover {
  color: var(--chat-text);
  text-decoration: underline;
  text-underline-offset: 2px;
}

.hitl-bulk-link.is-deny:hover {
  color: var(--el-color-danger);
}

.hitl-dialog__sep {
  opacity: 0.45;
}

.hitl-dialog__actions {
  display: inline-flex;
  gap: 8px;
}

@media (max-width: 767px) {
  :global(.el-dialog.hitl-dialog) {
    width: calc(100vw - 24px) !important;
  }

  .hitl-dialog__footer {
    flex-direction: column;
    align-items: stretch;
    gap: 10px;
  }

  .hitl-dialog__bulk {
    justify-content: center;
  }

  .hitl-dialog__actions {
    justify-content: flex-end;
  }
}
</style>
