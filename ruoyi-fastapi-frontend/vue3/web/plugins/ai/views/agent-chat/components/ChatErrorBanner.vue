<template>
  <Transition name="banner">
    <div
      v-if="reconnecting || message"
      :class="['chat-banner', { 'is-info': reconnecting && !message }]"
      role="status"
    >
      <el-icon class="chat-banner__icon">
        <Loading
          v-if="reconnecting && !message"
          class="is-spinning"
        />
        <WarningFilled v-else />
      </el-icon>
      <span class="chat-banner__text">
        {{ message || t('plugin.ai:agentChat.reconnecting') }}
      </span>
      <button
        v-if="message && retryable"
        type="button"
        class="chat-banner__action"
        @click="$emit('retry')"
      >
        {{ t('plugin.ai:agentChat.retry') }}
      </button>
      <button
        v-if="message && dismissible"
        type="button"
        class="chat-banner__close"
        :aria-label="t('plugin.ai:agentChat.close')"
        @click="$emit('dismiss')"
      >
        <el-icon><Close /></el-icon>
      </button>
    </div>
  </Transition>
</template>

<script setup>
import { Close, Loading, WarningFilled } from '@element-plus/icons-vue'
import { t } from '../../../i18n'

defineProps({
  message: {
    type: String,
    default: '',
  },
  reconnecting: {
    type: Boolean,
    default: false,
  },
  retryable: {
    type: Boolean,
    default: true,
  },
  dismissible: {
    type: Boolean,
    default: true,
  },
})

defineEmits(['retry', 'dismiss'])
</script>

<style scoped>
.chat-banner {
  display: flex;
  align-items: center;
  gap: 8px;
  width: calc(100% - 2 * var(--chat-gutter));
  max-width: var(--chat-content-max);
  margin: 10px auto 0;
  padding: 9px 13px;
  border: 1px solid var(--el-color-danger-light-7);
  border-radius: var(--chat-radius-md);
  background: var(--el-color-danger-light-9);
  color: var(--chat-danger);
  font-size: var(--chat-fs-meta);
  line-height: 1.5;
}

.chat-banner.is-info {
  border-color: var(--chat-border);
  background: var(--chat-fill);
  color: var(--chat-muted);
}

.chat-banner__icon {
  flex: none;
  font-size: 13px;
}

.chat-banner__text {
  min-width: 0;
  flex: 1;
  overflow-wrap: anywhere;
}

.chat-banner__action {
  flex: none;
  padding: 2px 0;
  border: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  font-weight: 600;
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 2px;
}

.chat-banner__close {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  padding: 0;
  border: 0;
  border-radius: var(--chat-radius-xs);
  background: transparent;
  color: inherit;
  cursor: pointer;
  opacity: 0.7;
}

.chat-banner__close:hover {
  background: var(--chat-fill);
  opacity: 1;
}

.is-spinning {
  animation: banner-spin 1s linear infinite;
}

.banner-enter-active,
.banner-leave-active {
  transition:
    opacity var(--chat-duration) var(--chat-ease),
    transform var(--chat-duration) var(--chat-ease);
}

.banner-enter-from,
.banner-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

@keyframes banner-spin {
  to {
    transform: rotate(360deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .is-spinning {
    animation: none;
  }

  .banner-enter-active,
  .banner-leave-active {
    transition: none;
  }
}
</style>
