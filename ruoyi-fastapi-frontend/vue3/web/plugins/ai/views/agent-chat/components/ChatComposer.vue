<template>
  <div class="composer-wrap">
    <div
      v-if="awaitingConfirm"
      class="composer-notice"
    >
      <el-icon><WarningFilled /></el-icon>
      <span class="composer-notice__text">{{ t('plugin.ai:agentChat.awaitingConfirmDesc') }}</span>
      <button
        type="button"
        class="composer-notice__action"
        @click="$emit('review')"
      >
        {{ t('plugin.ai:agentChat.reviewConfirm') }}
      </button>
    </div>

    <div :class="['composer', { 'is-disabled': disabled }]">
      <el-input
        ref="inputRef"
        :model-value="modelValue"
        class="composer__input"
        type="textarea"
        :autosize="{ minRows: 2, maxRows: 8 }"
        :disabled="disabled"
        :placeholder="placeholder"
        :aria-label="t('plugin.ai:agentChat.composerPlaceholder')"
        @update:model-value="$emit('update:modelValue', $event)"
        @keydown="onKeydown"
      />
      <div class="composer__footer">
        <div class="composer__hints">
          <span class="composer__hint">{{ t('plugin.ai:agentChat.composerHint') }}</span>
          <span
            v-if="charCount > 18000"
            class="composer__counter"
            >{{ charCount }} / 20000</span
          >
        </div>
        <button
          v-if="streaming"
          type="button"
          class="composer__action is-stop"
          :disabled="stopping || disabled"
          :aria-label="t('plugin.ai:agentChat.stop')"
          @click="$emit('stop')"
        >
          <el-icon :class="{ 'is-spinning': stopping }">
            <Loading v-if="stopping" />
            <VideoPause v-else />
          </el-icon>
          <span class="composer__action-label">{{
            stopping ? t('plugin.ai:agentChat.stopping') : t('plugin.ai:agentChat.stop')
          }}</span>
        </button>
        <button
          v-else
          type="button"
          class="composer__action is-send"
          :disabled="sendDisabled"
          :aria-label="t('plugin.ai:agentChat.send')"
          @click="submit"
        >
          <el-icon><Promotion /></el-icon>
          <span class="composer__action-label">{{ t('plugin.ai:agentChat.send') }}</span>
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { Loading, Promotion, VideoPause, WarningFilled } from '@element-plus/icons-vue'
import { t } from '../../../i18n'

const props = defineProps({
  modelValue: {
    type: String,
    default: '',
  },
  disabled: {
    type: Boolean,
    default: false,
  },
  streaming: {
    type: Boolean,
    default: false,
  },
  sending: {
    type: Boolean,
    default: false,
  },
  stopping: {
    type: Boolean,
    default: false,
  },
  awaitingConfirm: {
    type: Boolean,
    default: false,
  },
  placeholder: {
    type: String,
    default: '',
  },
})

const emit = defineEmits(['update:modelValue', 'send', 'stop', 'review'])
const inputRef = ref(null)

const charCount = computed(() => props.modelValue.length)
const sendDisabled = computed(
  () => props.disabled || props.sending || props.awaitingConfirm || !props.modelValue.trim()
)

const submit = () => {
  if (sendDisabled.value) {
    return
  }
  emit('send')
}

const onKeydown = (event) => {
  if (event.key !== 'Enter' || event.shiftKey) {
    return
  }
  if (event.isComposing || event.keyCode === 229) {
    return
  }
  event.preventDefault()
  submit()
}

const focus = () => {
  inputRef.value?.focus?.()
}

defineExpose({ focus })
</script>

<style scoped>
.composer-wrap {
  width: 100%;
}

.composer-notice {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
  padding: 9px 13px;
  border: 1px solid var(--el-color-warning-light-7);
  border-radius: var(--chat-radius-md);
  background: var(--el-color-warning-light-9);
  color: var(--el-color-warning-dark-2);
  font-size: var(--chat-fs-meta);
  line-height: 1.5;
}

.composer-notice .el-icon {
  flex: none;
  font-size: 14px;
}

.composer-notice__text {
  min-width: 0;
  flex: 1;
}

.composer-notice__action {
  flex: none;
  padding: 2px 0;
  border: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  font-size: var(--chat-fs-meta);
  font-weight: 600;
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 3px;
}

.composer {
  border: 1px solid var(--chat-border-strong);
  border-radius: var(--chat-radius-lg);
  background: var(--chat-surface);
  box-shadow: var(--chat-composer-shadow);
  transition:
    border-color var(--chat-m-out) var(--chat-ease),
    box-shadow var(--chat-m-out) var(--chat-ease),
    background-color var(--chat-m-out) var(--chat-ease);
}

.composer:hover:not(.is-disabled):not(:focus-within) {
  border-color: color-mix(in srgb, var(--chat-text) 24%, var(--chat-border-strong));
}

.composer:focus-within {
  border-color: color-mix(in srgb, var(--chat-accent) 56%, var(--chat-border-strong));
  box-shadow:
    var(--chat-composer-shadow),
    0 0 0 3px var(--chat-focus-ring);
}

.composer.is-disabled {
  background: var(--chat-fill-subtle);
  box-shadow: none;
}

.composer__input {
  display: block;
}

.composer__input :deep(.el-textarea__inner) {
  min-height: 56px !important;
  padding: 14px 18px 6px;
  border: 0;
  background: transparent;
  box-shadow: none;
  caret-color: var(--chat-accent);
  color: var(--chat-text);
  font-family: inherit;
  font-size: var(--chat-fs-body);
  line-height: 1.62;
  resize: none;
}

.composer__input :deep(.el-textarea__inner::placeholder) {
  color: var(--chat-muted);
}

.composer__footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 6px 12px 10px 18px;
}

.composer__hints {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 10px;
  color: var(--chat-muted);
  font-size: var(--chat-fs-meta);
  white-space: nowrap;
}

.composer__counter {
  color: var(--chat-warning);
  font-variant-numeric: tabular-nums;
}

.composer__action {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 36px;
  padding: 0 15px;
  border: 1px solid transparent;
  border-radius: var(--chat-radius-sm);
  font: inherit;
  font-size: var(--chat-fs-sub);
  font-weight: 500;
  cursor: pointer;
  outline: none;
  transition:
    background-color var(--chat-m-out) var(--chat-ease),
    color var(--chat-m-out) var(--chat-ease),
    border-color var(--chat-m-out) var(--chat-ease),
    box-shadow var(--chat-m-out) var(--chat-ease),
    opacity var(--chat-m-out) var(--chat-ease),
    transform var(--chat-m-press) var(--chat-ease);
}

.composer__action .el-icon {
  font-size: 15px;
}

.composer__action.is-send {
  min-width: 36px;
  background: var(--chat-accent);
  box-shadow: 0 1px 2px color-mix(in srgb, var(--chat-accent) 32%, transparent);
  color: #fff;
}

@media (hover: hover) and (pointer: fine) {
  .composer__action.is-send:not(:disabled):hover {
    background: color-mix(in srgb, var(--chat-accent) 88%, var(--chat-text));
    box-shadow: 0 4px 12px color-mix(in srgb, var(--chat-accent) 30%, transparent);
    transform: translateY(-1px);
  }

  .composer__action.is-stop:not(:disabled):hover {
    transform: translateY(-1px);
  }
}

.composer__action:not(:disabled):active {
  transform: translateY(1px) scale(0.985);
}

.composer__action.is-send:disabled {
  background: var(--chat-fill);
  box-shadow: none;
  color: var(--chat-muted);
  cursor: not-allowed;
  opacity: 0.72;
}

.composer__action.is-stop {
  border-color: var(--chat-border-strong);
  background: var(--chat-surface);
  color: var(--chat-text);
}

.composer__action.is-stop:not(:disabled):hover {
  border-color: color-mix(in srgb, var(--chat-danger) 48%, var(--chat-border-strong));
  background: var(--el-color-danger-light-9);
  color: var(--chat-danger);
}

.composer__action:focus-visible {
  box-shadow: 0 0 0 3px var(--chat-focus-ring);
}

.is-spinning {
  animation: composer-spin 1s linear infinite;
}

@keyframes composer-spin {
  to {
    transform: rotate(360deg);
  }
}

@media (max-width: 767px) {
  .composer__hint {
    display: none;
  }

  .composer__action-label {
    display: none;
  }

  .composer__action {
    width: 34px;
    height: 34px;
    padding: 0;
    border-radius: var(--chat-radius-pill);
  }

  .composer__footer {
    padding-left: 14px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .is-spinning {
    animation: none;
  }

  .composer__action:hover,
  .composer__action:active {
    transform: none;
  }
}
</style>
