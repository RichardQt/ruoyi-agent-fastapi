<template>
  <article class="user-message">
    <div class="user-message__meta">
      <span>{{ t('plugin.ai:agentChat.me') }}</span>
      <span
        v-if="timeLabel"
        class="user-message__time"
        >{{ timeLabel }}</span
      >
    </div>
    <div class="user-message__bubble">{{ text }}</div>
  </article>
</template>

<script setup>
import { computed } from 'vue'
import dayjs from 'dayjs'
import { t } from '../../../i18n'
import { toTimestamp } from '../../../utils/agent/format'

const props = defineProps({
  message: {
    type: Object,
    required: true,
  },
})

const text = computed(() =>
  (props.message.blocks || [])
    .filter((block) => block.kind === 'text')
    .map((block) => block.text)
    .join('\n\n')
)

const timeLabel = computed(() => {
  const timestamp = toTimestamp(props.message.createdAt)
  return timestamp ? dayjs(timestamp).format('HH:mm') : ''
})
</script>

<style scoped>
.user-message {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  margin: 20px 0 26px;
}

.user-message__meta {
  display: flex;
  align-items: center;
  gap: 7px;
  margin: 0 4px 6px 0;
  color: var(--chat-muted);
  font-size: var(--chat-fs-meta);
  line-height: 1.3;
}

.user-message__time {
  font-variant-numeric: tabular-nums;
  opacity: 0.85;
}

.user-message__bubble {
  max-width: min(76%, 600px);
  padding: 12px 17px;
  border: 1px solid var(--chat-user-bubble-border);
  border-radius: var(--chat-radius-lg) var(--chat-radius-lg) 4px var(--chat-radius-lg);
  background: var(--chat-user-bubble);
  box-shadow: var(--chat-inner-highlight);
  color: var(--chat-text);
  font-size: var(--chat-fs-body);
  line-height: 1.68;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

@media (max-width: 767px) {
  .user-message {
    margin: 18px 0 22px;
  }

  .user-message__bubble {
    max-width: 88%;
    padding: 11px 15px;
  }
}
</style>
