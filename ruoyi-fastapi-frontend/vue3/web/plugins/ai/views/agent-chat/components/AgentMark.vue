<template>
  <span
    :class="['agent-mark', { 'is-active': active }]"
    :style="markStyle"
    aria-hidden="true"
  >
    <span class="agent-mark__glyph">
      <i style="height: 38%" />
      <i style="height: 74%" />
      <i style="height: 50%" />
    </span>
  </span>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  size: {
    type: Number,
    default: 30,
  },
  active: {
    type: Boolean,
    default: false,
  },
})

const markStyle = computed(() => ({
  width: `${props.size}px`,
  height: `${props.size}px`,
  borderRadius: `${Math.max(8, Math.round(props.size * 0.28))}px`,
  '--agent-mark-bar-width': `${Math.max(2, Math.round(props.size * 0.08))}px`,
  '--agent-mark-gap': `${Math.max(2, Math.round(props.size * 0.075))}px`,
}))
</script>

<style scoped>
.agent-mark {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  border: 1px solid
    color-mix(
      in srgb,
      var(--chat-accent, var(--el-color-primary)) 26%,
      var(--chat-border, var(--el-border-color-lighter))
    );
  background: radial-gradient(
    circle at 30% 18%,
    color-mix(
        in srgb,
        var(--chat-accent, var(--el-color-primary)) 18%,
        var(--chat-surface, var(--el-bg-color-overlay))
      )
      0%,
    color-mix(
        in srgb,
        var(--chat-accent, var(--el-color-primary)) 7%,
        var(--chat-surface, var(--el-bg-color-overlay))
      )
      62%,
    var(--chat-surface, var(--el-bg-color-overlay)) 100%
  );
  box-shadow: var(--chat-inner-highlight, none);
  color: var(--chat-accent, var(--el-color-primary));
  user-select: none;
}

.agent-mark__glyph {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: var(--agent-mark-gap);
  height: 48%;
}

.agent-mark__glyph i {
  display: block;
  width: var(--agent-mark-bar-width);
  min-height: 3px;
  border-radius: 999px;
  background: currentColor;
  transform-origin: center;
}

.agent-mark__glyph i:nth-child(2) {
  opacity: 0.94;
}

.agent-mark__glyph i:nth-child(3) {
  opacity: 0.66;
}

.agent-mark.is-active .agent-mark__glyph i {
  animation: mark-wave 1.5s var(--chat-ease, cubic-bezier(0.2, 0.8, 0.2, 1)) infinite;
}

.agent-mark.is-active .agent-mark__glyph i:nth-child(2) {
  animation-delay: 140ms;
}

.agent-mark.is-active .agent-mark__glyph i:nth-child(3) {
  animation-delay: 280ms;
}

@keyframes mark-wave {
  0%,
  100% {
    transform: scaleY(1);
    opacity: 0.72;
  }
  50% {
    transform: scaleY(0.64);
    opacity: 1;
  }
}

@media (prefers-reduced-motion: reduce) {
  .agent-mark.is-active .agent-mark__glyph i {
    animation: none;
  }
}
</style>
