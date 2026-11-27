<template>
  <TransitionGroup
    name="message"
    tag="div"
    class="message-list"
  >
    <div
      v-for="message in messages"
      :key="message.id"
      class="message-row"
    >
      <ChatMessageUser
        v-if="message.role === 'user'"
        :message="message"
      />
      <ChatMessageAssistant
        v-else
        :message="message"
        :agent-name="agentName"
      />
    </div>
    <div
      v-if="showWaiting"
      key="waiting"
      class="message-list__waiting"
      role="status"
    >
      <AgentMark
        :size="30"
        active
      />
      <div class="waiting-dots">
        <span />
        <span />
        <span />
      </div>
    </div>
  </TransitionGroup>
</template>

<script setup>
import { computed } from 'vue'
import AgentMark from './AgentMark.vue'
import ChatMessageAssistant from './ChatMessageAssistant.vue'
import ChatMessageUser from './ChatMessageUser.vue'

const props = defineProps({
  messages: {
    type: Array,
    default: () => [],
  },
  waitingForReply: {
    type: Boolean,
    default: false,
  },
  agentName: {
    type: String,
    default: '',
  },
})

const showWaiting = computed(
  () =>
    props.waitingForReply &&
    !props.messages.some((message) => message.role === 'assistant' && message.streaming)
)
</script>

<style scoped>
.message-list {
  display: flex;
  width: 100%;
  flex-direction: column;
}

.message-row {
  width: 100%;
}

.message-list__waiting {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 2px 0 20px;
}

.waiting-dots {
  display: flex;
  align-items: center;
  gap: 4px;
  height: 24px;
}

.waiting-dots span {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--chat-muted);
  animation: waiting-bounce 1.4s ease-in-out infinite both;
}

.waiting-dots span:nth-child(2) {
  animation-delay: 0.16s;
}

.waiting-dots span:nth-child(3) {
  animation-delay: 0.32s;
}

.message-enter-active,
.message-leave-active {
  transition:
    opacity var(--chat-duration) var(--chat-ease),
    transform var(--chat-duration) var(--chat-ease);
}

.message-enter-from {
  opacity: 0;
  transform: translateY(6px);
}

.message-leave-to {
  opacity: 0;
}

@keyframes waiting-bounce {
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

@media (prefers-reduced-motion: reduce) {
  .waiting-dots span {
    animation: none;
  }

  .message-enter-active,
  .message-leave-active {
    transition: none;
  }
}
</style>
