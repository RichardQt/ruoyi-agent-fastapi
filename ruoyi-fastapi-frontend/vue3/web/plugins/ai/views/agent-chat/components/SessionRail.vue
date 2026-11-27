<template>
  <aside class="session-rail">
    <div class="session-rail__header">
      <div class="session-rail__brand">
        <AgentMark :size="26" />
        <span class="session-rail__brand-title">{{ t('plugin.ai:agentChat.workspace') }}</span>
      </div>
      <el-tooltip
        :content="t('plugin.ai:agentChat.collapseSessions')"
        placement="right"
        :show-after="300"
      >
        <button
          type="button"
          class="rail-collapse-btn"
          :aria-label="t('plugin.ai:agentChat.collapseSessions')"
          @click="$emit('collapse')"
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
              d="M11 6.25 9.25 8 11 9.75"
              stroke="currentColor"
              stroke-width="1.35"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
          </svg>
        </button>
      </el-tooltip>
    </div>

    <div class="session-rail__actions">
      <button
        type="button"
        class="new-chat-button"
        @click="$emit('new')"
      >
        <el-icon><Plus /></el-icon>
        <span>{{ t('plugin.ai:agentChat.newChat') }}</span>
      </button>

      <label class="session-search">
        <el-icon class="session-search__icon"><Search /></el-icon>
        <input
          v-model="query"
          class="session-search__input"
          type="search"
          autocomplete="off"
          :placeholder="t('plugin.ai:agentChat.search')"
          :aria-label="t('plugin.ai:agentChat.search')"
        />
        <button
          v-if="query"
          class="session-search__clear"
          type="button"
          :aria-label="t('plugin.ai:agentChat.cancel')"
          @click="query = ''"
        >
          <el-icon><Close /></el-icon>
        </button>
      </label>
    </div>

    <div class="session-rail__scroll">
      <template v-if="loading">
        <div
          v-for="index in 4"
          :key="'skeleton-' + index"
          class="session-skeleton"
        >
          <span class="session-skeleton__dot" />
          <span
            class="session-skeleton__bar"
            :style="{ width: 58 + ((index * 11) % 30) + '%' }"
          />
        </div>
      </template>

      <template v-else-if="filteredGroups.length">
        <section
          v-for="group in filteredGroups"
          :key="group.key"
          class="session-group"
        >
          <h3 class="session-group__title">{{ group.label }}</h3>
          <div
            v-for="session in group.items"
            :key="session.sessionId"
            :class="['session-item', { 'is-active': session.sessionId === currentSessionId }]"
            role="button"
            tabindex="0"
            @click="$emit('select', session)"
            @keydown.enter="$emit('select', session)"
            @keydown.space.prevent="$emit('select', session)"
          >
            <el-icon class="session-item__icon"><ChatLineRound /></el-icon>
            <span class="session-item__title">{{ displayTitle(session) }}</span>
            <span class="session-item__time">{{ sessionTime(session) }}</span>
            <span
              class="session-item__menu"
              @click.stop
            >
              <el-dropdown
                trigger="click"
                placement="bottom-end"
                @command="(command) => handleCommand(command, session)"
              >
                <button
                  class="session-item__menu-button"
                  type="button"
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
                      command="delete"
                      divided
                    >
                      <el-icon><Delete /></el-icon>
                      {{ t('plugin.ai:agentChat.delete') }}
                    </el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </span>
          </div>
        </section>
      </template>

      <div
        v-else
        class="session-rail__empty"
      >
        <el-icon><ChatDotRound /></el-icon>
        <span>{{
          query ? t('plugin.ai:agentChat.searchEmpty') : t('plugin.ai:agentChat.noSessions')
        }}</span>
      </div>
    </div>

    <div class="session-rail__footer">
      <button
        type="button"
        class="rail-link"
        @click="goModelSettings"
      >
        <el-icon><Setting /></el-icon>
        <span>{{ t('plugin.ai:agentChat.modelSettings') }}</span>
      </button>
      <span :class="['service-state', { 'is-online': online }]">
        <i class="service-state__dot" />
        {{ online ? t('plugin.ai:agentChat.connected') : t('plugin.ai:agentChat.offline') }}
      </span>
    </div>
  </aside>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import dayjs from 'dayjs'
import utc from 'dayjs/plugin/utc'
import {
  ChatDotRound,
  ChatLineRound,
  Close,
  Delete,
  EditPen,
  MoreFilled,
  Plus,
  Search,
  Setting,
} from '@element-plus/icons-vue'
import { t } from '../../../i18n'
import { toTimestamp } from '../../../utils/agent/format'
import AgentMark from './AgentMark.vue'

dayjs.extend(utc)

const props = defineProps({
  sessions: {
    type: Array,
    default: () => [],
  },
  currentSessionId: {
    type: String,
    default: '',
  },
  loading: {
    type: Boolean,
    default: false,
  },
  online: {
    type: Boolean,
    default: false,
  },
  displayTitle: {
    type: Function,
    required: true,
  },
})

const emit = defineEmits(['new', 'select', 'rename', 'delete', 'collapse'])
const router = useRouter()
const query = ref('')

const sessionTime = (session) => {
  const timestamp = toTimestamp(session.updatedAt || session.createdAt)
  if (!timestamp) {
    return ''
  }
  const value = dayjs(timestamp)
  return value.isSame(dayjs(), 'day') ? value.format('HH:mm') : value.format('MM/DD')
}

const groupKey = (session) => {
  const timestamp = toTimestamp(session.updatedAt || session.createdAt)
  if (!timestamp) {
    return 'earlier'
  }
  const value = dayjs(timestamp)
  if (value.isSame(dayjs(), 'day')) {
    return 'today'
  }
  if (value.isSame(dayjs().subtract(1, 'day'), 'day')) {
    return 'yesterday'
  }
  if (value.isAfter(dayjs().subtract(7, 'day').startOf('day'))) {
    return 'week'
  }
  return 'earlier'
}

const filteredGroups = computed(() => {
  const keyword = query.value.trim().toLowerCase()
  const filtered = props.sessions.filter((session) => {
    if (!keyword) {
      return true
    }
    return String(props.displayTitle(session) || '')
      .toLowerCase()
      .includes(keyword)
  })
  const order = ['today', 'yesterday', 'week', 'earlier']
  const labels = {
    today: t('plugin.ai:agentChat.groupToday'),
    yesterday: t('plugin.ai:agentChat.groupYesterday'),
    week: t('plugin.ai:agentChat.groupWeek'),
    earlier: t('plugin.ai:agentChat.groupEarlier'),
  }
  const buckets = new Map()
  for (const session of filtered) {
    const key = groupKey(session)
    if (!buckets.has(key)) {
      buckets.set(key, [])
    }
    buckets.get(key).push(session)
  }
  return order
    .filter((key) => buckets.has(key))
    .map((key) => ({ key, label: labels[key], items: buckets.get(key) }))
})

const handleCommand = (command, session) => {
  if (command === 'rename') {
    emit('rename', session)
  } else if (command === 'delete') {
    emit('delete', session)
  }
}

const goModelSettings = () => {
  router.push(router.hasRoute('AiModel') ? { name: 'AiModel' } : '/ai/model')
}
</script>

<style scoped>
.session-rail {
  display: flex;
  flex-direction: column;
  width: var(--chat-rail-width);
  height: 100%;
  margin: 0;
  padding: 0;
  border-radius: 0;
  border-right: 1px solid var(--chat-border);
  background: var(--chat-rail);
  color: var(--chat-text);
  font-size: 13px;
  line-height: 1.5;
}

.session-rail__header {
  display: flex;
  flex: none;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  height: var(--chat-header-height);
  padding: 0 10px 0 14px;
  border-bottom: 1px solid var(--chat-border);
}

.session-rail__brand {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 9px;
}

.session-rail__brand-title {
  overflow: hidden;
  color: var(--chat-text);
  font-size: 13.5px;
  font-weight: 600;
  letter-spacing: -0.01em;
  line-height: 1.3;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rail-collapse-btn {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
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

.rail-collapse-btn:hover,
.rail-collapse-btn:focus-visible {
  background: var(--chat-fill);
  color: var(--chat-text);
}

.rail-collapse-btn:active {
  transform: scale(0.95);
}

.rail-collapse-btn:focus-visible {
  border-color: var(--chat-accent-border);
  box-shadow: 0 0 0 2px var(--chat-focus-ring);
}

.panel-icon {
  width: 16px;
  height: 16px;
}

.session-rail__actions {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px 12px 10px;
}

.new-chat-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  width: 100%;
  height: 36px;
  padding: 0 12px;
  border: 1px solid color-mix(in srgb, var(--chat-accent) 26%, transparent);
  border-radius: var(--chat-radius-sm);
  background: var(--chat-accent);
  box-shadow: 0 1px 2px color-mix(in srgb, var(--chat-accent) 28%, transparent);
  color: #fff;
  font: inherit;
  font-size: var(--chat-fs-sub);
  font-weight: 550;
  line-height: 1;
  cursor: pointer;
  outline: none;
  transition:
    background-color var(--chat-m-out) var(--chat-ease),
    box-shadow var(--chat-m-out) var(--chat-ease),
    transform var(--chat-m-press) var(--chat-ease);
}

@media (hover: hover) and (pointer: fine) {
  .new-chat-button:hover {
    background: color-mix(in srgb, var(--chat-accent) 88%, var(--chat-text));
    box-shadow: 0 4px 12px color-mix(in srgb, var(--chat-accent) 28%, transparent);
    transform: translateY(-1px);
  }
}

.new-chat-button:active {
  transform: translateY(1px) scale(0.985);
}

.new-chat-button:focus-visible {
  box-shadow: 0 0 0 3px var(--chat-focus-ring);
}

.new-chat-button .el-icon {
  font-size: 14px;
}

.session-search {
  display: flex;
  align-items: center;
  gap: 7px;
  height: 34px;
  margin: 0;
  padding: 0 10px;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-sm);
  background: var(--chat-surface);
  color: var(--chat-muted);
  font-weight: 400;
  transition:
    border-color var(--chat-m-out) var(--chat-ease),
    box-shadow var(--chat-m-out) var(--chat-ease);
}

.session-search:hover:not(:focus-within) {
  border-color: var(--chat-border-strong);
}

.session-search:focus-within {
  border-color: var(--chat-accent-border);
  box-shadow: 0 0 0 2px var(--chat-focus-ring);
}

.session-search__icon {
  flex: none;
  font-size: 13px;
}

.session-search__input {
  width: 100%;
  min-width: 0;
  border: 0;
  outline: 0;
  background: transparent;
  color: var(--chat-text);
  font: inherit;
  font-size: var(--chat-fs-sub);
  font-weight: 400;
  line-height: 1.4;
}

.session-search__input::placeholder {
  color: var(--chat-muted);
}

.session-search__input::-webkit-search-cancel-button {
  display: none;
}

.session-search__clear {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  padding: 0;
  border: 0;
  border-radius: 50%;
  background: transparent;
  color: var(--chat-muted);
  cursor: pointer;
}

.session-search__clear:hover {
  background: var(--chat-fill);
  color: var(--chat-text);
}

.session-rail__scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 2px 10px 14px;
  scrollbar-width: thin;
}

.session-group + .session-group {
  margin-top: 10px;
}

.session-group__title {
  margin: 8px 8px 4px;
  color: var(--chat-muted);
  font-size: var(--chat-fs-label);
  font-weight: 550;
  letter-spacing: 0.02em;
  line-height: 1.4;
}

.session-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
  height: 36px;
  margin: 2px 0;
  padding: 0 8px 0 11px;
  border-radius: var(--chat-radius-sm);
  color: var(--chat-text);
  cursor: pointer;
  outline: none;
  transition:
    background-color var(--chat-m-out) var(--chat-ease),
    color var(--chat-m-out) var(--chat-ease);
}

.session-item::before {
  position: absolute;
  top: 50%;
  left: 2px;
  width: 3px;
  height: 16px;
  border-radius: var(--chat-radius-pill);
  background: var(--chat-accent);
  content: '';
  opacity: 0;
  transform: translateY(-50%);
  transition: opacity var(--chat-m-in) var(--chat-ease);
}

.session-item:hover {
  background: var(--chat-fill);
}

.session-item:focus-visible {
  box-shadow: 0 0 0 2px var(--chat-focus-ring);
}

.session-item.is-active {
  background: var(--chat-accent-soft);
  color: var(--el-color-primary);
  font-weight: 500;
}

.session-item.is-active::before {
  opacity: 1;
}

.session-item__icon {
  flex: none;
  font-size: 13.5px;
  color: var(--chat-muted);
  opacity: 0.85;
}

.session-item.is-active .session-item__icon {
  color: var(--el-color-primary);
  opacity: 1;
}

.session-item__title {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  font-size: 13px;
  line-height: 1.4;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.session-item__time {
  flex: none;
  color: var(--chat-muted);
  font-size: 10.5px;
  font-variant-numeric: tabular-nums;
  opacity: 0.8;
}

.session-item__menu {
  display: none;
  flex: none;
}

.session-item:hover .session-item__menu,
.session-item.is-active .session-item__menu {
  display: inline-flex;
}

.session-item:hover .session-item__time,
.session-item.is-active .session-item__time {
  display: none;
}

.session-item__menu-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  padding: 0;
  border: 0;
  border-radius: var(--chat-radius-xs);
  background: transparent;
  color: var(--chat-muted);
  cursor: pointer;
  outline: none;
}

.session-item__menu-button:hover,
.session-item__menu-button:focus-visible {
  background: var(--chat-border);
  color: var(--chat-text);
}

.session-rail__empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 44px 12px;
  color: var(--chat-muted);
  font-size: var(--chat-fs-sub);
  line-height: 1.5;
  text-align: center;
}

.session-rail__empty .el-icon {
  font-size: 22px;
  opacity: 0.6;
}

.session-skeleton {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 36px;
  padding: 0 10px;
}

.session-skeleton__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--chat-border);
}

.session-skeleton__bar {
  height: 8px;
  border-radius: 4px;
  background: linear-gradient(
    90deg,
    var(--chat-fill) 25%,
    var(--chat-border) 37%,
    var(--chat-fill) 63%
  );
  background-size: 400% 100%;
  animation: rail-shimmer 1.4s ease infinite;
}

.session-rail__footer {
  display: flex;
  flex: none;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  height: 48px;
  padding: 0 12px;
  border-top: 1px solid var(--chat-border);
}

.rail-link {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 9px;
  border: 0;
  border-radius: var(--chat-radius-sm);
  background: transparent;
  color: var(--chat-muted);
  font: inherit;
  font-size: var(--chat-fs-meta);
  cursor: pointer;
  transition:
    background-color var(--chat-m-out) var(--chat-ease),
    color var(--chat-m-out) var(--chat-ease);
}

.rail-link:hover {
  background: var(--chat-fill);
  color: var(--chat-text);
}

.rail-link .el-icon {
  font-size: 14px;
}

.service-state {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 9px;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-pill);
  background: var(--chat-surface);
  color: var(--chat-muted);
  font-size: var(--chat-fs-label);
  line-height: 1.4;
  white-space: nowrap;
}

.service-state__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--chat-muted);
  opacity: 0.55;
}

.service-state.is-online .service-state__dot {
  background: var(--chat-success);
  opacity: 1;
}

@keyframes rail-shimmer {
  0% {
    background-position: 100% 50%;
  }
  100% {
    background-position: 0 50%;
  }
}

@media (max-width: 1199px) and (min-width: 992px) {
  .session-rail {
    width: 244px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .session-skeleton__bar {
    animation: none;
  }

  .new-chat-button:hover,
  .new-chat-button:active,
  .rail-collapse-btn:active {
    transform: none;
  }
}
</style>
