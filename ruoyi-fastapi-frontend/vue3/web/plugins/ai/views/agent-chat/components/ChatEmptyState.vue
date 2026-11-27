<template>
  <div class="empty-state">
    <template v-if="!online">
      <div class="empty-state__status-wrap">
        <span class="empty-state__badge is-warning">
          <el-icon><WarningFilled /></el-icon>
        </span>
        <h1 class="empty-state__title">{{ t('plugin.ai:agentChat.serviceUnavailableTitle') }}</h1>
        <p class="empty-state__subtitle">{{ t('plugin.ai:agentChat.serviceUnavailableDesc') }}</p>
        <div class="empty-state__actions">
          <el-button
            type="primary"
            :icon="Refresh"
            @click="$emit('retry')"
          >
            {{ t('plugin.ai:agentChat.retryConnection') }}
          </el-button>
        </div>
        <code class="empty-state__command">ai-service/scripts/run-dev.ps1</code>
      </div>
    </template>

    <template v-else-if="!hasModels">
      <div class="empty-state__status-wrap">
        <span class="empty-state__badge">
          <el-icon><Cpu /></el-icon>
        </span>
        <h1 class="empty-state__title">{{ t('plugin.ai:agentChat.noModelsTitle') }}</h1>
        <p class="empty-state__subtitle">{{ t('plugin.ai:agentChat.noModelsDesc') }}</p>
        <div class="empty-state__actions">
          <el-button
            type="primary"
            :icon="Setting"
            @click="goModelSettings"
          >
            {{ t('plugin.ai:agentChat.goModelSettings') }}
          </el-button>
        </div>
      </div>
    </template>

    <template v-else>
      <div class="empty-state__intro">
        <div class="empty-state__hero">
          <span
            class="empty-state__glow"
            aria-hidden="true"
          />
          <AgentMark
            :size="52"
            class="empty-state__mark"
          />
        </div>
        <p
          v-if="agentName"
          class="empty-state__eyebrow"
        >
          {{ agentName }}
        </p>
        <h1 class="empty-state__title">{{ t('plugin.ai:agentChat.emptyTitle') }}</h1>
        <p class="empty-state__subtitle">{{ t('plugin.ai:agentChat.emptySubtitle') }}</p>
      </div>

      <div class="suggestion-grid">
        <button
          v-for="suggestion in suggestions"
          :key="suggestion.id"
          type="button"
          class="suggestion-card"
          @click="$emit('suggest', suggestionPrompt(suggestion.id))"
        >
          <span class="suggestion-card__icon">
            <el-icon><component :is="suggestion.icon" /></el-icon>
          </span>
          <span class="suggestion-card__head">
            <span class="suggestion-card__title">{{ suggestionTitle(suggestion.id) }}</span>
            <svg
              class="suggestion-card__arrow"
              viewBox="0 0 12 12"
              fill="none"
              aria-hidden="true"
            >
              <path
                d="M2.5 6h7M6.75 3.25 9.5 6 6.75 8.75"
                stroke="currentColor"
                stroke-width="1.35"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
          </span>
          <span class="suggestion-card__text">{{ suggestionPrompt(suggestion.id) }}</span>
        </button>
      </div>
    </template>
  </div>
</template>

<script setup>
import {
  Connection,
  Cpu,
  DataLine,
  List,
  Refresh,
  Search,
  Setting,
  WarningFilled,
} from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import { t } from '../../../i18n'
import AgentMark from './AgentMark.vue'

defineProps({
  online: {
    type: Boolean,
    default: true,
  },
  hasModels: {
    type: Boolean,
    default: false,
  },
  agentName: {
    type: String,
    default: '',
  },
})

defineEmits(['retry', 'suggest'])

const router = useRouter()

const suggestions = [
  { id: 'debug', icon: Search },
  { id: 'api', icon: Connection },
  { id: 'sql', icon: DataLine },
  { id: 'runbook', icon: List },
]

const suggestionTitle = (id) => {
  switch (id) {
    case 'debug':
      return t('plugin.ai:agentChat.suggestions.debugTitle')
    case 'api':
      return t('plugin.ai:agentChat.suggestions.apiTitle')
    case 'sql':
      return t('plugin.ai:agentChat.suggestions.sqlTitle')
    case 'runbook':
      return t('plugin.ai:agentChat.suggestions.runbookTitle')
    default:
      return ''
  }
}

const suggestionPrompt = (id) => {
  switch (id) {
    case 'debug':
      return t('plugin.ai:agentChat.suggestions.debugPrompt')
    case 'api':
      return t('plugin.ai:agentChat.suggestions.apiPrompt')
    case 'sql':
      return t('plugin.ai:agentChat.suggestions.sqlPrompt')
    case 'runbook':
      return t('plugin.ai:agentChat.suggestions.runbookPrompt')
    default:
      return ''
  }
}

const goModelSettings = () => {
  router.push(router.hasRoute('AiModel') ? { name: 'AiModel' } : '/ai/model')
}
</script>

<style scoped>
.empty-state {
  position: relative;
  display: flex;
  width: 100%;
  max-width: 680px;
  flex-direction: column;
  align-items: center;
  margin: auto;
  padding: 24px 0 20px;
  text-align: center;
}

.empty-state__intro,
.empty-state__status-wrap {
  display: flex;
  flex-direction: column;
  align-items: center;
  animation: hero-enter var(--chat-m-enter) var(--chat-ease-enter) both;
}

.empty-state__hero {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 18px;
}

.empty-state__glow {
  position: absolute;
  width: 240px;
  height: 140px;
  border-radius: 50%;
  background: radial-gradient(
    ellipse at center,
    var(--chat-hero-glow) 0%,
    color-mix(in srgb, var(--chat-hero-glow) 42%, transparent) 42%,
    transparent 74%
  );
  pointer-events: none;
}

.empty-state__mark {
  position: relative;
  z-index: 1;
  box-shadow: var(--chat-shadow-xs), var(--chat-inner-highlight);
}

.empty-state__eyebrow {
  margin: 0 0 10px;
  padding: 3px 11px;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-pill);
  background: var(--chat-fill-subtle);
  color: var(--chat-muted);
  font-size: var(--chat-fs-meta);
  font-weight: 500;
  letter-spacing: 0.01em;
  line-height: 1.4;
}

.empty-state__badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 48px;
  margin-bottom: 16px;
  border: 1px solid var(--chat-accent-border);
  border-radius: var(--chat-radius-md);
  background: var(--chat-accent-soft);
  color: var(--chat-accent);
}

.empty-state__badge.is-warning {
  border-color: var(--el-color-warning-light-7);
  background: var(--el-color-warning-light-9);
  color: var(--chat-warning);
}

.empty-state__badge .el-icon {
  font-size: 20px;
}

.empty-state__title {
  margin: 0;
  color: var(--chat-text);
  font-size: var(--chat-fs-display);
  font-weight: 650;
  letter-spacing: -0.03em;
  line-height: 1.24;
}

.empty-state__subtitle {
  max-width: 480px;
  margin: 10px 0 0;
  color: var(--chat-ink-secondary);
  font-size: 14.5px;
  line-height: 1.65;
}

.empty-state__actions {
  margin-top: 22px;
}

.empty-state__command {
  margin-top: 18px;
  padding: 7px 12px;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-sm);
  background: var(--chat-code-bg);
  color: var(--chat-muted);
  font-family: var(--chat-mono);
  font-size: var(--chat-fs-meta);
}

.suggestion-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  width: 100%;
  margin-top: 32px;
  text-align: left;
  animation: hero-enter var(--chat-m-enter) var(--chat-ease-enter) 70ms both;
}

.suggestion-card {
  display: grid;
  grid-template-columns: 36px 1fr;
  grid-template-rows: auto auto;
  column-gap: 13px;
  row-gap: 5px;
  padding: 16px 18px;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-lg);
  background: var(--chat-surface);
  box-shadow: var(--chat-inner-highlight);
  font: inherit;
  text-align: left;
  cursor: pointer;
  outline: none;
  transition:
    border-color var(--chat-m-out) var(--chat-ease),
    background-color var(--chat-m-out) var(--chat-ease),
    box-shadow var(--chat-m-out) var(--chat-ease),
    transform var(--chat-m-press) var(--chat-ease);
}

@media (hover: hover) and (pointer: fine) {
  .suggestion-card:hover {
    border-color: var(--chat-accent-border);
    box-shadow: var(--chat-shadow-sm), var(--chat-inner-highlight);
    transform: translateY(var(--chat-lift));
    transition-duration: var(--chat-m-in), var(--chat-m-in), var(--chat-m-in), var(--chat-m-in);
  }
}

.suggestion-card:active {
  transform: translateY(1px) scale(0.99);
}

.suggestion-card:hover .suggestion-card__icon,
.suggestion-card:focus-visible .suggestion-card__icon {
  border-color: var(--chat-accent-border);
  background: var(--chat-accent-soft);
  color: var(--chat-accent);
}

.suggestion-card:hover .suggestion-card__arrow,
.suggestion-card:focus-visible .suggestion-card__arrow {
  color: var(--chat-accent);
  opacity: 1;
  transform: translateX(3px);
}

.suggestion-card:focus-visible {
  border-color: var(--chat-accent-border);
  box-shadow: 0 0 0 3px var(--chat-focus-ring);
}

.suggestion-card__icon {
  display: inline-flex;
  grid-row: span 2;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  border: 1px solid transparent;
  border-radius: var(--chat-radius-sm);
  background: var(--chat-fill);
  color: var(--chat-muted);
  transition:
    background-color var(--chat-m-in) var(--chat-ease),
    border-color var(--chat-m-in) var(--chat-ease),
    color var(--chat-m-in) var(--chat-ease);
}

.suggestion-card__icon .el-icon {
  font-size: 16px;
}

.suggestion-card__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.suggestion-card__title {
  color: var(--chat-text);
  font-size: var(--chat-fs-ui);
  font-weight: 600;
  letter-spacing: -0.01em;
  line-height: 1.4;
}

.suggestion-card__arrow {
  flex: none;
  width: 13px;
  height: 13px;
  color: var(--chat-muted);
  opacity: 0.42;
  transition:
    color var(--chat-m-out) var(--chat-ease),
    opacity var(--chat-m-out) var(--chat-ease),
    transform var(--chat-m-out) var(--chat-ease);
}

.suggestion-card__text {
  display: -webkit-box;
  overflow: hidden;
  color: var(--chat-ink-secondary);
  font-size: var(--chat-fs-sub);
  line-height: 1.55;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

@keyframes hero-enter {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@media (max-width: 767px) {
  .empty-state {
    padding: 18px 0 12px;
  }

  .suggestion-grid {
    grid-template-columns: 1fr;
    margin-top: 24px;
  }

  .suggestion-card {
    padding: 14px 16px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .empty-state__intro,
  .empty-state__status-wrap,
  .suggestion-grid {
    animation: none;
  }

  .suggestion-card:hover,
  .suggestion-card:active,
  .suggestion-card:hover .suggestion-card__arrow,
  .suggestion-card:focus-visible .suggestion-card__arrow {
    transform: none;
  }
}
</style>
