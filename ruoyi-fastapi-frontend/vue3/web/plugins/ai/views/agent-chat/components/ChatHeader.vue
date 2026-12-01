<template>
  <header class="chat-header">
    <div class="chat-header__left">
      <div
        v-if="!railVisible"
        class="chat-header__rail-controls"
      >
        <el-tooltip
          :content="t('plugin.ai:agentChat.expandSessions')"
          placement="bottom"
          :show-after="300"
        >
          <button
            type="button"
            class="icon-button"
            :aria-label="t('plugin.ai:agentChat.expandSessions')"
            @click="$emit('toggle-rail')"
          >
            <svg
              class="panel-icon"
              viewBox="0 0 16 16"
              fill="none"
              aria-hidden="true"
            >
              <rect
                x="1.75"
                y="2.25"
                width="12.5"
                height="11.5"
                rx="2.25"
                stroke="currentColor"
                stroke-width="1.35"
              />
              <path
                d="M6 2.5v11"
                stroke="currentColor"
                stroke-width="1.35"
              />
              <path
                d="M9.25 6.25 11 8 9.25 9.75"
                stroke="currentColor"
                stroke-width="1.35"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
          </button>
        </el-tooltip>

        <el-tooltip
          :content="t('plugin.ai:agentChat.newChat')"
          placement="bottom"
          :show-after="300"
        >
          <button
            type="button"
            class="icon-button"
            :aria-label="t('plugin.ai:agentChat.newChat')"
            @click="$emit('new-chat')"
          >
            <el-icon><Plus /></el-icon>
          </button>
        </el-tooltip>

        <span class="chat-header__divider" />
      </div>

      <AgentMark
        v-if="!railVisible && !sessionTitle"
        :size="24"
        class="chat-header__mark"
      />

      <div class="chat-header__identity">
        <div class="chat-header__title-row">
          <span class="chat-header__title">{{ sessionTitle || agentName }}</span>
          <span
            v-if="hasSession && permissionMode === 'explore'"
            class="chat-header__mode-pill"
          >
            <el-icon><View /></el-icon>
            {{ t('plugin.ai:agentChat.exploreModeBadge') }}
          </span>
        </div>
        <span
          :class="[
            'chat-header__state',
            {
              'is-offline': status === 'offline' || status === 'error',
              'is-busy': status === 'streaming' || status === 'confirm',
            },
          ]"
        >
          <i class="chat-header__state-dot" />
          <span
            v-if="sessionTitle"
            class="chat-header__agent-sub"
            >{{ agentName }}</span
          >
          <span
            v-if="sessionTitle"
            class="chat-header__state-sep"
            >·</span
          >
          <span>{{ stateLabel }}</span>
        </span>
      </div>
    </div>

    <div class="chat-header__right">
      <div class="model-picker">
        <el-select
          v-if="models.length"
          :model-value="activeModelId"
          class="model-select"
          size="small"
          filterable
          :disabled="streaming"
          :placeholder="modelCode || t('plugin.ai:agentChat.chooseModel')"
          :aria-label="t('plugin.ai:agentChat.chooseModel')"
          @update:model-value="$emit('select-model', $event)"
        >
          <template #prefix>
            <el-icon class="model-select__prefix"><Cpu /></el-icon>
          </template>
          <el-option
            v-for="model in models"
            :key="model.modelId"
            :value="model.modelId"
            :label="model.modelName || model.modelCode"
          >
            <div class="model-option">
              <span class="model-option__name">{{ model.modelName || model.modelCode }}</span>
              <span class="model-option__meta">{{ model.provider }} · {{ model.modelCode }}</span>
            </div>
          </el-option>
        </el-select>
        <div
          v-else-if="hasSession && modelCode"
          class="model-chip"
        >
          <el-icon><Cpu /></el-icon>
          <span class="model-chip__code">{{ modelCode }}</span>
          <span
            v-if="modelProvider"
            class="model-chip__provider"
            >{{ modelProvider }}</span
          >
        </div>

        <el-tooltip
          v-if="syncError"
          :content="syncError || t('plugin.ai:agentChat.modelSyncErrorHint')"
          placement="bottom"
        >
          <el-icon class="model-sync-warn"><WarningFilled /></el-icon>
        </el-tooltip>
      </div>

      <span class="chat-header__divider is-right" />

      <div class="chat-header__tools">
        <el-tooltip
          :content="t('plugin.ai:agentChat.agentSettings')"
          placement="bottom"
          :show-after="300"
        >
          <button
            type="button"
            class="icon-button"
            :aria-label="t('plugin.ai:agentChat.agentSettings')"
            @click="$emit('open-agent-settings')"
          >
            <el-icon><Setting /></el-icon>
          </button>
        </el-tooltip>

        <el-tooltip
          :content="
            inspectorVisible
              ? t('plugin.ai:agentChat.collapseInspector')
              : t('plugin.ai:agentChat.expandInspector')
          "
          placement="bottom"
          :show-after="300"
        >
          <button
            type="button"
            :class="[
              'icon-button',
              'chat-header__inspector-toggle',
              { 'is-active': inspectorVisible },
            ]"
            :aria-label="
              inspectorVisible
                ? t('plugin.ai:agentChat.collapseInspector')
                : t('plugin.ai:agentChat.expandInspector')
            "
            :aria-pressed="inspectorVisible"
            @click="$emit('toggle-inspector')"
          >
            <svg
              class="panel-icon"
              viewBox="0 0 16 16"
              fill="none"
              aria-hidden="true"
            >
              <rect
                x="1.75"
                y="2.25"
                width="12.5"
                height="11.5"
                rx="2.25"
                stroke="currentColor"
                stroke-width="1.35"
              />
              <path
                d="M10 2.5v11"
                stroke="currentColor"
                stroke-width="1.35"
              />
            </svg>
            <span
              v-if="resourceCount > 0 && !inspectorVisible"
              class="icon-button__badge"
              >{{ resourceCount }}</span
            >
          </button>
        </el-tooltip>

        <el-dropdown
          v-if="hasSession"
          trigger="click"
          placement="bottom-end"
          @command="$emit('session-command', $event)"
        >
          <button
            type="button"
            class="icon-button"
            :aria-label="t('plugin.ai:agentChat.sessionActions')"
          >
            <el-icon><MoreFilled /></el-icon>
          </button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="rename">
                <el-icon><EditPen /></el-icon>
                {{ t('plugin.ai:agentChat.rename') }}
              </el-dropdown-item>
              <el-dropdown-item
                command="perm-default"
                divided
              >
                <el-icon><Check v-if="permissionMode === 'default'" /><Lock v-else /></el-icon>
                {{ t('plugin.ai:agentChat.permissionDefault') }}
              </el-dropdown-item>
              <el-dropdown-item command="perm-explore">
                <el-icon><Check v-if="permissionMode === 'explore'" /><View v-else /></el-icon>
                {{ t('plugin.ai:agentChat.permissionExplore') }}
              </el-dropdown-item>
              <el-dropdown-item
                command="delete"
                divided
              >
                <el-icon><Delete /></el-icon>
                {{ t('plugin.ai:agentChat.delete') }}
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </div>
  </header>
</template>

<script setup>
import { computed } from 'vue'
import {
  Check,
  Cpu,
  Delete,
  EditPen,
  Lock,
  MoreFilled,
  Plus,
  Setting,
  View,
  WarningFilled,
} from '@element-plus/icons-vue'
import { t } from '../../../i18n'
import AgentMark from './AgentMark.vue'

const props = defineProps({
  agentName: {
    type: String,
    default: '',
  },
  status: {
    type: String,
    default: 'idle',
  },
  sessionTitle: {
    type: String,
    default: '',
  },
  hasSession: {
    type: Boolean,
    default: false,
  },
  streaming: {
    type: Boolean,
    default: false,
  },
  modelCode: {
    type: String,
    default: '',
  },
  modelProvider: {
    type: String,
    default: '',
  },
  models: {
    type: Array,
    default: () => [],
  },
  selectedModelId: {
    type: [Number, String, null],
    default: null,
  },
  sessionModelId: {
    type: [Number, String, null],
    default: null,
  },
  syncError: {
    type: String,
    default: '',
  },
  permissionMode: {
    type: String,
    default: 'default',
  },
  railVisible: {
    type: Boolean,
    default: true,
  },
  inspectorVisible: {
    type: Boolean,
    default: false,
  },
  resourceCount: {
    type: Number,
    default: 0,
  },
})

defineEmits([
  'select-model',
  'toggle-rail',
  'new-chat',
  'toggle-inspector',
  'open-agent-settings',
  'session-command',
])

const activeModelId = computed(() =>
  props.hasSession ? (props.sessionModelId ?? props.selectedModelId) : props.selectedModelId
)

const stateLabel = computed(() => {
  switch (props.status) {
    case 'streaming':
      return t('plugin.ai:agentChat.replying')
    case 'confirm':
      return t('plugin.ai:agentChat.awaitingConfirmShort')
    case 'offline':
      return t('plugin.ai:agentChat.offline')
    case 'error':
      return t('plugin.ai:agentChat.connectionIssue')
    default:
      return t('plugin.ai:agentChat.online')
  }
})
</script>

<style scoped>
.chat-header {
  display: flex;
  flex: none;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  height: var(--chat-header-height);
  padding: 0 18px;
  border-bottom: 1px solid var(--chat-border);
  background: var(--chat-canvas);
}

.chat-header__left,
.chat-header__right {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 10px;
}

.chat-header__left {
  flex: 1;
}

.chat-header__rail-controls {
  display: inline-flex;
  flex: none;
  align-items: center;
  gap: 4px;
}

.chat-header__mark {
  flex: none;
}

.chat-header__identity {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 1px;
}

.chat-header__title-row {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 8px;
}

.chat-header__title {
  overflow: hidden;
  color: var(--chat-text);
  font-size: var(--chat-fs-ui);
  font-weight: 600;
  letter-spacing: -0.015em;
  line-height: 1.3;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chat-header__mode-pill {
  display: inline-flex;
  flex: none;
  align-items: center;
  gap: 4px;
  height: 20px;
  padding: 0 8px;
  border: 1px solid color-mix(in srgb, var(--chat-warning) 28%, transparent);
  border-radius: var(--chat-radius-pill);
  background: var(--el-color-warning-light-9);
  color: var(--el-color-warning-dark-2);
  font-size: var(--chat-fs-label);
  font-weight: 500;
  white-space: nowrap;
}

.chat-header__mode-pill .el-icon {
  font-size: 11px;
}

.chat-header__state {
  display: inline-flex;
  min-width: 0;
  align-items: center;
  gap: 5px;
  color: var(--chat-muted);
  font-size: var(--chat-fs-meta);
  line-height: 1.3;
  white-space: nowrap;
}

.chat-header__agent-sub {
  overflow: hidden;
  max-width: 140px;
  text-overflow: ellipsis;
}

.chat-header__state-sep {
  opacity: 0.45;
}

.chat-header__state-dot {
  width: 6px;
  height: 6px;
  flex: none;
  border-radius: 50%;
  background: var(--chat-success);
}

.chat-header__state.is-busy .chat-header__state-dot {
  background: var(--chat-accent);
}

.chat-header__state.is-offline .chat-header__state-dot {
  background: var(--chat-muted);
}

.chat-header__divider {
  width: 1px;
  height: 16px;
  margin: 0 4px;
  background: var(--chat-border);
}

.chat-header__right {
  flex: none;
  justify-content: flex-end;
}

.chat-header__tools {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.model-picker {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.model-sync-warn {
  color: var(--chat-warning);
  font-size: 15px;
}

.icon-button {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  padding: 0;
  border: 1px solid transparent;
  border-radius: var(--chat-radius-sm);
  background: transparent;
  color: var(--chat-muted);
  cursor: pointer;
  outline: none;
  transition:
    background-color var(--chat-m-out) var(--chat-ease),
    color var(--chat-m-out) var(--chat-ease),
    border-color var(--chat-m-out) var(--chat-ease),
    transform var(--chat-m-press) var(--chat-ease);
}

.icon-button:hover,
.icon-button:focus-visible {
  background: var(--chat-fill);
  color: var(--chat-text);
}

.icon-button:active {
  transform: scale(0.95);
}

.icon-button:focus-visible {
  border-color: var(--chat-accent-border);
  box-shadow: 0 0 0 2px var(--chat-focus-ring);
}

.icon-button.is-active {
  border-color: var(--chat-accent-border);
  background: var(--chat-accent-soft);
  color: var(--chat-accent);
}

.icon-button__badge {
  position: absolute;
  top: 2px;
  right: 2px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 14px;
  height: 14px;
  padding: 0 3px;
  border-radius: var(--chat-radius-pill);
  background: var(--chat-accent);
  color: #fff;
  font-size: 9.5px;
  font-weight: 600;
  line-height: 1;
}

.panel-icon {
  width: 16px;
  height: 16px;
}

.model-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 10px;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-sm);
  background: var(--chat-fill-subtle);
  color: var(--chat-muted);
  font-size: var(--chat-fs-meta);
  white-space: nowrap;
}

.model-chip .el-icon {
  font-size: 13px;
}

.model-chip__code {
  color: var(--chat-text);
  font-family: var(--chat-mono);
  font-size: 11.5px;
}

.model-chip__provider {
  padding-left: 6px;
  border-left: 1px solid var(--chat-border);
  color: var(--chat-muted);
  font-size: var(--chat-fs-label);
}

.model-select {
  width: 218px;
}

.model-select__prefix {
  color: var(--chat-muted);
  font-size: 13px;
}

.model-select :deep(.el-select__wrapper) {
  min-height: 32px;
  padding: 0 10px;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-sm);
  background: var(--chat-surface);
  box-shadow: var(--chat-inner-highlight);
  font-size: var(--chat-fs-sub);
  transition:
    border-color var(--chat-m-out) var(--chat-ease),
    box-shadow var(--chat-m-out) var(--chat-ease);
}

.model-select :deep(.el-select__wrapper:hover) {
  border-color: var(--chat-border-strong);
}

.model-select :deep(.el-select__wrapper.is-focused) {
  border-color: var(--chat-accent-border);
  box-shadow: 0 0 0 2px var(--chat-focus-ring);
}

.model-option {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 16px;
}

.model-option__name {
  color: var(--el-text-color-primary);
  font-size: 13px;
}

.model-option__meta {
  color: var(--el-text-color-secondary);
  font-family: var(--chat-mono);
  font-size: 10.5px;
}

@media (max-width: 991px) {
  .chat-header {
    padding: 0 14px;
  }

  .chat-header__agent-sub,
  .chat-header__state-sep {
    display: none;
  }

  .model-select {
    width: 164px;
  }
}

@media (max-width: 767px) {
  .chat-header {
    gap: 8px;
    padding: 0 10px;
  }

  .chat-header__divider.is-right,
  .chat-header__mode-pill {
    display: none;
  }

  .chat-header__left {
    min-width: 72px;
  }

  .chat-header__right {
    flex: 0 1 auto;
    gap: 4px;
    min-width: 0;
  }

  .chat-header__tools {
    gap: 0;
  }

  .icon-button {
    width: 30px;
    height: 30px;
  }

  .chat-header__divider:not(.is-right) {
    display: none;
  }

  .model-chip__provider {
    display: none;
  }

  .model-picker {
    min-width: 0;
  }

  .model-select {
    width: 108px;
    min-width: 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .icon-button:active {
    transform: none;
  }
}
</style>
