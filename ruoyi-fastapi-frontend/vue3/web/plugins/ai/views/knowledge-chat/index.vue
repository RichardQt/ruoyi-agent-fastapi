<template>
  <div
    ref="rootRef"
    class="kbc-page kb-workbench-theme agent-chat-theme"
    :style="workbenchStyle"
  >
    <KnowledgeChatRail
      v-if="!isCompact"
      ref="railRef"
      :datasets="datasets"
      :selected-dataset-ids="selectedDatasetIds"
      :stats="stats"
      :is-admin="isAdmin"
      :loading="loadingOptions"
      :health-online="health.online"
      :health-message="health.message"
      :sessions="sessions"
      :active-session-id="activeSessionId"
      @update:selected-dataset-ids="handleUpdateSelectedDatasets"
      @refresh="fetchOptions"
      @new-session="handleNewSession"
      @select-session="handleSelectSession"
      @rename-session="handleRenameSession"
      @delete-session="handleDeleteSession"
    />

    <main class="kbc-main">
      <!-- Top Header -->
      <header class="kbc-header">
        <div class="kbc-header__left">
          <el-button
            v-if="isCompact"
            size="small"
            text
            circle
            :aria-label="t('plugin.ai:knowledgeChat.openRail')"
            @click="mobileRailOpen = true"
          >
            <el-icon><Expand /></el-icon>
          </el-button>

          <h1
            class="kbc-header__title"
            :title="activeSessionTitle"
          >
            {{ activeSessionTitle }}
          </h1>
        </div>

        <div class="kbc-header__right">
          <el-select
            v-model="selectedModelId"
            size="small"
            class="kbc-model-select"
            :placeholder="t('plugin.ai:chooseAModel')"
            :loading="loadingOptions"
            :disabled="streaming"
          >
            <el-option
              v-for="model in chatModels"
              :key="model.modelId"
              :label="model.modelName || model.modelCode"
              :value="model.modelId"
            >
              <div class="kbc-model-opt">
                <span>{{ model.modelName || model.modelCode }}</span>
                <span class="kbc-model-opt__provider">{{ model.provider }}</span>
              </div>
            </el-option>
          </el-select>

          <el-popover
            placement="bottom-end"
            :width="300"
            trigger="click"
          >
            <template #reference>
              <el-button
                size="small"
                text
                :title="t('plugin.ai:knowledgeChat.retrievalSettings')"
              >
                <el-icon><Setting /></el-icon>
                <span class="kbc-hide-xs">{{
                  t('plugin.ai:knowledgeChat.retrievalSettings')
                }}</span>
              </el-button>
            </template>

            <div class="kbc-params-popover">
              <div class="kbc-param-row">
                <span class="kbc-param-label">{{
                  t('plugin.ai:knowledgeBase.retrievalTopK')
                }}</span>
                <el-input-number
                  v-model="retrievalConfig.topK"
                  :min="1"
                  :max="30"
                  size="small"
                  controls-position="right"
                />
              </div>

              <div class="kbc-param-col">
                <div class="kbc-param-row">
                  <span class="kbc-param-label">{{
                    t('plugin.ai:knowledgeBase.retrievalThreshold')
                  }}</span>
                  <span class="kb-tabular">{{
                    retrievalConfig.similarityThreshold.toFixed(2)
                  }}</span>
                </div>
                <el-slider
                  v-model="retrievalConfig.similarityThreshold"
                  :min="0"
                  :max="1"
                  :step="0.05"
                  :show-tooltip="false"
                />
              </div>

              <div class="kbc-param-col">
                <div class="kbc-param-row">
                  <span class="kbc-param-label">{{
                    t('plugin.ai:knowledgeBase.retrievalVectorWeight')
                  }}</span>
                  <span class="kb-tabular">{{
                    retrievalConfig.vectorSimilarityWeight.toFixed(2)
                  }}</span>
                </div>
                <el-slider
                  v-model="retrievalConfig.vectorSimilarityWeight"
                  :min="0"
                  :max="1"
                  :step="0.05"
                  :show-tooltip="false"
                />
              </div>

              <div class="kbc-param-row">
                <span class="kbc-param-label">{{ t('plugin.ai:knowledgeChat.historyTurns') }}</span>
                <el-input-number
                  v-model="retrievalConfig.historyRounds"
                  :min="0"
                  :max="8"
                  size="small"
                  controls-position="right"
                />
              </div>

              <div class="kbc-param-row">
                <span class="kbc-param-label">{{
                  t('plugin.ai:knowledgeBase.retrievalUseKg')
                }}</span>
                <el-switch
                  v-model="retrievalConfig.useKg"
                  size="small"
                />
              </div>
            </div>
          </el-popover>

          <el-button
            size="small"
            :type="inspectorOpen ? 'primary' : undefined"
            plain
            @click="toggleInspector"
          >
            <el-icon><Document /></el-icon>
            <span class="kbc-hide-xs">{{ t('plugin.ai:knowledgeChat.citationsTitle') }}</span>
            <span
              v-if="inspectedCitations.length > 0"
              class="kbc-header-badge kb-tabular"
            >
              {{ inspectedCitations.length }}
            </span>
          </el-button>
        </div>
      </header>

      <!-- Selected Knowledge Bases Strip -->
      <div class="kbc-selected-bar">
        <span class="kbc-selected-bar__label">
          {{ t('plugin.ai:knowledgeChat.activeKbScope') }}
        </span>

        <div
          v-if="selectedDatasets.length > 0"
          class="kbc-selected-bar__chips"
        >
          <span
            v-for="ds in selectedDatasets"
            :key="ds.id"
            class="kbc-kb-chip"
          >
            <el-icon :size="11">
              <Unlock v-if="ds.visibility === 'public'" />
              <Lock v-else />
            </el-icon>
            <span class="kbc-kb-chip__name">{{ ds.name }}</span>
            <button
              type="button"
              class="kbc-kb-chip__remove"
              :disabled="streaming"
              :aria-label="t('plugin.ai:knowledgeChat.removeKb')"
              @click="removeSelectedDataset(ds.id)"
            >
              <el-icon :size="11"><Close /></el-icon>
            </button>
          </span>
        </div>

        <span
          v-else
          class="kbc-selected-bar__empty"
        >
          {{ t('plugin.ai:knowledgeChat.noKbSelectedPrompt') }}
        </span>

        <el-button
          v-if="isCompact"
          link
          type="primary"
          size="small"
          @click="mobileRailOpen = true"
        >
          {{ t('plugin.ai:knowledgeChat.pickKbs') }}
        </el-button>
      </div>

      <!-- Error Banner -->
      <div
        v-if="bannerError"
        class="kbc-error-banner"
        role="alert"
      >
        <div class="kbc-error-banner__msg">
          <el-icon><WarningFilled /></el-icon>
          <span>{{ bannerError }}</span>
        </div>
        <div class="kbc-error-banner__actions">
          <el-button
            link
            size="small"
            @click="fetchOptions"
          >
            {{ t('plugin.ai:knowledgeBase.retry') }}
          </el-button>
          <el-button
            link
            size="small"
            @click="bannerError = ''"
          >
            <el-icon><Close /></el-icon>
          </el-button>
        </div>
      </div>

      <!-- Message Thread -->
      <div
        ref="threadRef"
        class="kbc-thread"
        role="log"
        aria-live="polite"
        :aria-busy="streaming"
      >
        <div class="kbc-thread__inner">
          <div
            v-if="messages.length === 0"
            class="kbc-empty-stage"
          >
            <el-icon
              class="kbc-empty-stage__icon"
              :size="34"
            >
              <Collection />
            </el-icon>
            <h2 class="kbc-empty-stage__title">{{ t('plugin.ai:knowledgeChat.emptyTitle') }}</h2>
            <p class="kbc-empty-stage__desc">
              {{
                selectedDatasets.length > 0
                  ? t('plugin.ai:knowledgeChat.emptyDescSelected', {
                      count: selectedDatasets.length,
                    })
                  : t('plugin.ai:knowledgeChat.emptyDescUnselected')
              }}
            </p>

            <div
              v-if="chatModels.length === 0 && !loadingOptions"
              class="kbc-empty-warning"
            >
              <span>{{ t('plugin.ai:knowledgeChat.noChatModelWarning') }}</span>
              <el-button
                link
                type="primary"
                size="small"
                @click="router.push('/ai/model')"
              >
                {{ t('plugin.ai:knowledgeBase.goToModelManagement') }}
              </el-button>
            </div>

            <div class="kbc-starters">
              <button
                v-for="prompt in starterPrompts"
                :key="prompt"
                type="button"
                class="kbc-starter-btn"
                :disabled="!canSend"
                @click="handleSend(prompt)"
              >
                <span>{{ prompt }}</span>
                <el-icon :size="13"><Right /></el-icon>
              </button>
            </div>
          </div>

          <template v-else>
            <KnowledgeChatMessage
              v-for="(msg, idx) in messages"
              :key="msg.id"
              :message="msg"
              :is-latest="idx === messages.length - 1"
              @inspect-citation="handleInspectCitation"
              @regenerate="handleRegenerate"
            />
          </template>
        </div>
      </div>

      <!-- Composer -->
      <div class="kbc-composer-wrap">
        <div class="kbc-composer">
          <textarea
            ref="inputRef"
            v-model="draftInput"
            rows="2"
            class="kbc-composer__input"
            :placeholder="composerPlaceholder"
            :disabled="streaming"
            @keydown.enter="handleEnterKey"
          />

          <div class="kbc-composer__bar">
            <span class="kbc-composer__hint">
              <template v-if="selectedDatasets.length === 0">
                {{ t('plugin.ai:knowledgeChat.hintSelectKbFirst') }}
              </template>
              <template v-else-if="!selectedModelId">
                {{ t('plugin.ai:knowledgeChat.hintSelectModelFirst') }}
              </template>
              <template v-else>
                {{ t('plugin.ai:knowledgeChat.composerHint', { count: selectedDatasets.length }) }}
              </template>
            </span>

            <div class="kbc-composer__actions">
              <el-button
                v-if="streaming"
                type="danger"
                plain
                size="small"
                @click="stopStreaming"
              >
                <el-icon><VideoPause /></el-icon>
                <span>{{ t('plugin.ai:stop') }}</span>
              </el-button>

              <el-button
                v-else
                type="primary"
                size="small"
                :disabled="!canSend || !draftInput.trim()"
                @click="handleSend()"
              >
                <el-icon><Promotion /></el-icon>
                <span>{{ t('plugin.ai:send') }}</span>
              </el-button>
            </div>
          </div>
        </div>
      </div>
    </main>

    <!-- Desktop Right Citation Inspector -->
    <CitationInspector
      v-if="!isCompactInspector && inspectorOpen"
      :citations="inspectedCitations"
      :doc-aggs="inspectedDocAggs"
      :retrieval-ms="inspectedRetrievalMs"
      :highlighted-index="highlightedCitationIndex"
      @close="inspectorOpen = false"
    />

    <!-- Mobile Left Rail Drawer -->
    <el-drawer
      v-if="isCompact"
      v-model="mobileRailOpen"
      direction="ltr"
      :with-header="false"
      size="316px"
      class="kb-drawer"
    >
      <KnowledgeChatRail
        style="width: 100%"
        :datasets="datasets"
        :selected-dataset-ids="selectedDatasetIds"
        :stats="stats"
        :is-admin="isAdmin"
        :loading="loadingOptions"
        :health-online="health.online"
        :health-message="health.message"
        :sessions="sessions"
        :active-session-id="activeSessionId"
        @update:selected-dataset-ids="handleUpdateSelectedDatasets"
        @refresh="fetchOptions"
        @new-session="
          () => {
            handleNewSession()
            mobileRailOpen = false
          }
        "
        @select-session="
          (id) => {
            handleSelectSession(id)
            mobileRailOpen = false
          }
        "
        @rename-session="handleRenameSession"
        @delete-session="handleDeleteSession"
      />
    </el-drawer>

    <!-- Compact Citation Inspector Drawer -->
    <el-drawer
      v-if="isCompactInspector"
      v-model="inspectorOpen"
      direction="rtl"
      :with-header="false"
      size="min(380px, 92vw)"
      class="kb-drawer"
    >
      <CitationInspector
        style="width: 100%"
        :citations="inspectedCitations"
        :doc-aggs="inspectedDocAggs"
        :retrieval-ms="inspectedRetrievalMs"
        :highlighted-index="highlightedCitationIndex"
        @close="inspectorOpen = false"
      />
    </el-drawer>
  </div>
</template>

<script setup>
import {
  computed,
  nextTick,
  onActivated,
  onBeforeUnmount,
  onMounted,
  reactive,
  ref,
  watch,
} from 'vue'
import { useRouter } from 'vue-router'
import {
  Close,
  Collection,
  Document,
  Expand,
  Lock,
  Promotion,
  Right,
  Setting,
  Unlock,
  VideoPause,
  WarningFilled,
} from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import useUserStore from '@/store/modules/user'
import { useI18n } from '../../i18n'
import { getKnowledgeChatOptions, streamKnowledgeChat } from '../../api/knowledge'
import { extractErrorMessage } from '../../utils/knowledge/format'
import KnowledgeChatRail from './components/KnowledgeChatRail.vue'
import CitationInspector from './components/CitationInspector.vue'
import KnowledgeChatMessage from './components/KnowledgeChatMessage.vue'
import '../knowledge/theme.css'
import '../agent-chat/theme.css'

defineOptions({ name: 'KnowledgeChat' })

const { t } = useI18n()
const router = useRouter()
const userStore = useUserStore()

const rootRef = ref(null)
const railRef = ref(null)
const threadRef = ref(null)
const inputRef = ref(null)

const topOffset = ref(84)
const viewportWidth = ref(typeof window !== 'undefined' ? window.innerWidth : 1280)
const isCompact = computed(() => viewportWidth.value < 992)
const isCompactInspector = computed(() => viewportWidth.value < 1260)
const mobileRailOpen = ref(false)

const workbenchStyle = computed(() => ({
  height: `calc(100dvh - ${topOffset.value}px)`,
}))

// Role & options state
const serverIsAdmin = ref(null)
const isAdmin = computed(() => {
  if (serverIsAdmin.value !== null) return serverIsAdmin.value
  const roles = userStore.roles || []
  const perms = userStore.permissions || []
  return Number(userStore.id) === 1 || roles.includes('admin') || perms.includes('*:*:*')
})

const loadingOptions = ref(false)
const datasets = ref([])
const stats = ref({ all: 0, mine: 0, public: 0, private: 0 })
const chatModels = ref([])
const health = reactive({ online: true, message: '' })
const bannerError = ref('')

// Session & chat state
const sessions = ref([])
const activeSessionId = ref('')
const selectedModelId = ref(null)
const draftInput = ref('')
const streaming = ref(false)
let activeAbortController = null

const retrievalConfig = reactive({
  topK: 8,
  similarityThreshold: 0.2,
  vectorSimilarityWeight: 0.3,
  useKg: false,
  historyRounds: 4,
})

// Citation inspector state
const inspectorOpen = ref(false)
const inspectedMessageId = ref('')
const highlightedCitationIndex = ref(0)

const storageKey = computed(() => `ruoyi.ai.knowledgeChat.v1.u${userStore.id || 'anon'}`)

const activeSession = computed(
  () => sessions.value.find((s) => s.id === activeSessionId.value) || null
)

const activeSessionTitle = computed(
  () => activeSession.value?.title || t('plugin.ai:knowledgeChat.newChatTitle')
)

const selectedDatasetIds = computed(() => activeSession.value?.datasetIds || [])

const selectedDatasets = computed(() => {
  const byId = new Map(datasets.value.map((d) => [d.id, d]))
  return selectedDatasetIds.value.map((id) => byId.get(id)).filter(Boolean)
})

const messages = computed(() => activeSession.value?.messages || [])

const inspectedMessage = computed(() => {
  const list = messages.value
  if (inspectedMessageId.value) {
    const exact = list.find((m) => m.id === inspectedMessageId.value)
    if (exact) return exact
  }
  for (let i = list.length - 1; i >= 0; i -= 1) {
    if (list[i].role === 'assistant' && list[i].citations?.length) {
      return list[i]
    }
  }
  return null
})

const inspectedCitations = computed(() => inspectedMessage.value?.citations || [])
const inspectedDocAggs = computed(() => inspectedMessage.value?.docAggs || [])
const inspectedRetrievalMs = computed(() => Number(inspectedMessage.value?.retrievalMs || 0))

const canSend = computed(
  () => !streaming.value && selectedDatasetIds.value.length > 0 && Boolean(selectedModelId.value)
)

const composerPlaceholder = computed(() =>
  selectedDatasets.value.length > 0
    ? t('plugin.ai:knowledgeChat.inputPlaceholder')
    : t('plugin.ai:knowledgeChat.inputPlaceholderNoKb')
)

const starterPrompts = computed(() => [
  t('plugin.ai:knowledgeChat.starter1'),
  t('plugin.ai:knowledgeChat.starter2'),
  t('plugin.ai:knowledgeChat.starter3'),
])

function makeId(prefix) {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
}

function createEmptySession(initialDatasetIds = []) {
  return {
    id: makeId('kbc'),
    title: t('plugin.ai:knowledgeChat.newChatTitle'),
    datasetIds: [...initialDatasetIds],
    messages: [],
    updatedAt: Date.now(),
  }
}

function loadSessionsFromStorage() {
  try {
    const raw = window.localStorage.getItem(storageKey.value)
    if (!raw) return
    const parsed = JSON.parse(raw)
    if (Array.isArray(parsed) && parsed.length > 0) {
      sessions.value = parsed.map((s) => ({
        id: s.id || makeId('kbc'),
        title: s.title || t('plugin.ai:knowledgeChat.newChatTitle'),
        datasetIds: Array.isArray(s.datasetIds) ? s.datasetIds : [],
        messages: Array.isArray(s.messages)
          ? s.messages.map((m) => ({ ...m, streaming: false }))
          : [],
        updatedAt: s.updatedAt || Date.now(),
      }))
      activeSessionId.value = sessions.value[0].id
    }
  } catch {
    // ignore corrupted storage
  }
}

function saveSessionsToStorage() {
  try {
    const serializable = sessions.value.slice(0, 30).map((s) => ({
      ...s,
      messages: (s.messages || []).slice(-40).map((m) => ({ ...m, streaming: false })),
    }))
    window.localStorage.setItem(storageKey.value, JSON.stringify(serializable))
  } catch {
    // ignore storage quota errors
  }
}

function ensureActiveSession() {
  if (!activeSession.value) {
    const defaultIds = datasets.value
      .filter((d) => d.chunkCount > 0)
      .slice(0, 2)
      .map((d) => d.id)
    const fallbackIds =
      defaultIds.length > 0 ? defaultIds : datasets.value.slice(0, 1).map((d) => d.id)
    const fresh = createEmptySession(fallbackIds)
    sessions.value = [fresh, ...sessions.value]
    activeSessionId.value = fresh.id
    saveSessionsToStorage()
  }
}

function pruneUnavailableDatasets() {
  const validIds = new Set(datasets.value.map((d) => d.id))
  for (const session of sessions.value) {
    session.datasetIds = (session.datasetIds || []).filter((id) => validIds.has(id))
  }
  if (
    activeSession.value &&
    activeSession.value.datasetIds.length === 0 &&
    datasets.value.length > 0
  ) {
    const parsedIds = datasets.value
      .filter((d) => d.chunkCount > 0)
      .slice(0, 2)
      .map((d) => d.id)
    activeSession.value.datasetIds = parsedIds.length > 0 ? parsedIds : [datasets.value[0].id]
  }
  saveSessionsToStorage()
}

function measureLayout() {
  if (typeof window === 'undefined') return
  viewportWidth.value = window.innerWidth
  if (rootRef.value) {
    const rect = rootRef.value.getBoundingClientRect()
    if (rect.top >= 0 && rect.top < 240) {
      topOffset.value = Math.round(rect.top)
    }
  }
}

async function scrollToBottom() {
  await nextTick()
  if (threadRef.value) {
    threadRef.value.scrollTop = threadRef.value.scrollHeight
  }
}

async function fetchOptions() {
  loadingOptions.value = true
  try {
    const res = await getKnowledgeChatOptions()
    const data = res?.data || {}
    datasets.value = data.datasets || []
    if (data.stats) stats.value = data.stats
    if (typeof data.isAdmin === 'boolean') serverIsAdmin.value = data.isAdmin
    chatModels.value = data.models || []
    health.online = Boolean(data.health?.online)
    health.message = data.health?.message || ''
    bannerError.value = data.datasetsError || (!health.online ? health.message : '')

    if (
      !selectedModelId.value ||
      !chatModels.value.some((m) => m.modelId === selectedModelId.value)
    ) {
      selectedModelId.value = chatModels.value[0]?.modelId || null
    }

    ensureActiveSession()
    pruneUnavailableDatasets()
  } catch (error) {
    bannerError.value = extractErrorMessage(error, t('plugin.ai:knowledgeChat.loadOptionsFailed'))
  } finally {
    loadingOptions.value = false
  }
}

function handleUpdateSelectedDatasets(nextIds) {
  ensureActiveSession()
  if (!activeSession.value) return
  activeSession.value.datasetIds = [...nextIds]
  saveSessionsToStorage()
}

function removeSelectedDataset(id) {
  if (!activeSession.value || streaming.value) return
  activeSession.value.datasetIds = activeSession.value.datasetIds.filter((item) => item !== id)
  saveSessionsToStorage()
}

function handleNewSession() {
  if (streaming.value) stopStreaming()
  const inheritIds = activeSession.value?.datasetIds?.length
    ? [...activeSession.value.datasetIds]
    : datasets.value.slice(0, 1).map((d) => d.id)
  const fresh = createEmptySession(inheritIds)
  sessions.value = [fresh, ...sessions.value]
  activeSessionId.value = fresh.id
  inspectedMessageId.value = ''
  highlightedCitationIndex.value = 0
  saveSessionsToStorage()
}

function handleSelectSession(sessionId) {
  if (streaming.value) stopStreaming()
  activeSessionId.value = sessionId
  inspectedMessageId.value = ''
  highlightedCitationIndex.value = 0
  scrollToBottom()
}

async function handleRenameSession(session) {
  try {
    const { value } = await ElMessageBox.prompt(
      t('plugin.ai:agentChat.renamePlaceholder'),
      t('plugin.ai:agentChat.renameTitle'),
      {
        inputValue: session.title,
        confirmButtonText: t('plugin.ai:confirm'),
        cancelButtonText: t('plugin.ai:cancel'),
      }
    )
    const trimmed = String(value || '').trim()
    if (trimmed) {
      session.title = trimmed
      saveSessionsToStorage()
    }
  } catch {
    // cancelled
  }
}

async function handleDeleteSession(session) {
  try {
    await ElMessageBox.confirm(
      t('plugin.ai:agentChat.deleteConfirm', { name: session.title }),
      t('plugin.ai:agentChat.deleteTitle'),
      {
        type: 'warning',
        confirmButtonText: t('plugin.ai:delete'),
        cancelButtonText: t('plugin.ai:cancel'),
      }
    )
  } catch {
    return
  }

  if (session.id === activeSessionId.value && streaming.value) {
    stopStreaming()
  }
  sessions.value = sessions.value.filter((s) => s.id !== session.id)
  if (activeSessionId.value === session.id) {
    activeSessionId.value = sessions.value[0]?.id || ''
    ensureActiveSession()
  }
  saveSessionsToStorage()
}

function toggleInspector() {
  inspectorOpen.value = !inspectorOpen.value
}

function handleInspectCitation({ message, index }) {
  inspectedMessageId.value = message.id
  highlightedCitationIndex.value = 0
  inspectorOpen.value = true
  nextTick(() => {
    highlightedCitationIndex.value = index
  })
}

function stopStreaming() {
  if (activeAbortController) {
    activeAbortController.abort()
    activeAbortController = null
  }
  streaming.value = false
  if (activeSession.value) {
    for (const msg of activeSession.value.messages) {
      if (msg.streaming) {
        msg.streaming = false
      }
    }
    saveSessionsToStorage()
  }
}

function handleEnterKey(event) {
  if (event.shiftKey || event.isComposing) return
  event.preventDefault()
  handleSend()
}

function buildRecentHistory(msgs) {
  const maxMsgs = Math.max(0, Number(retrievalConfig.historyRounds) || 0) * 2
  if (maxMsgs === 0) return []
  return msgs
    .filter((m) => (m.role === 'user' || m.role === 'assistant') && m.content?.trim() && !m.error)
    .slice(-maxMsgs)
    .map((m) => ({
      role: m.role,
      content: m.content.trim(),
    }))
}

async function handleSend(presetQuestion) {
  const text = String(presetQuestion ?? draftInput.value).trim()
  if (!text) return
  if (selectedDatasetIds.value.length === 0) {
    ElMessage.warning(t('plugin.ai:knowledgeChat.hintSelectKbFirst'))
    return
  }
  if (!selectedModelId.value) {
    ElMessage.warning(t('plugin.ai:knowledgeChat.hintSelectModelFirst'))
    return
  }
  if (streaming.value) return

  ensureActiveSession()
  const session = activeSession.value
  if (!session) return

  const historyPayload = buildRecentHistory(session.messages)

  if (session.messages.length === 0) {
    session.title = text.length > 26 ? `${text.slice(0, 26)}…` : text
  }

  const userMsg = {
    id: makeId('u'),
    role: 'user',
    content: text,
    createdAt: Date.now(),
  }
  const assistantMsg = reactive({
    id: makeId('a'),
    role: 'assistant',
    content: '',
    thinking: '',
    citations: [],
    docAggs: [],
    retrievalMs: 0,
    elapsedMs: 0,
    usage: null,
    modelName: '',
    stage: 'retrieving',
    datasetCount: session.datasetIds.length,
    streaming: true,
    error: '',
    createdAt: Date.now(),
  })

  session.messages.push(userMsg, assistantMsg)
  session.updatedAt = Date.now()
  draftInput.value = ''
  inspectedMessageId.value = assistantMsg.id
  highlightedCitationIndex.value = 0
  saveSessionsToStorage()
  await scrollToBottom()

  await executeStreamTurn(session, assistantMsg, text, historyPayload)
}

async function handleRegenerate() {
  if (streaming.value || !activeSession.value) return
  const session = activeSession.value
  const list = session.messages
  if (list.length < 2) return
  const last = list[list.length - 1]
  const prevUser = list[list.length - 2]
  if (last.role !== 'assistant' || prevUser.role !== 'user') return

  const historyPayload = buildRecentHistory(list.slice(0, -2))
  last.content = ''
  last.thinking = ''
  last.citations = []
  last.docAggs = []
  last.retrievalMs = 0
  last.elapsedMs = 0
  last.usage = null
  last.error = ''
  last.stage = 'retrieving'
  last.datasetCount = session.datasetIds.length
  last.createdAt = Date.now()
  last.streaming = true
  inspectedMessageId.value = last.id
  highlightedCitationIndex.value = 0

  await executeStreamTurn(session, last, prevUser.content, historyPayload)
}

async function executeStreamTurn(session, assistantMsg, question, historyPayload) {
  streaming.value = true
  activeAbortController = new AbortController()

  try {
    await streamKnowledgeChat(
      {
        question,
        datasetIds: [...session.datasetIds],
        modelId: selectedModelId.value,
        history: historyPayload,
        topK: retrievalConfig.topK,
        similarityThreshold: retrievalConfig.similarityThreshold,
        vectorSimilarityWeight: retrievalConfig.vectorSimilarityWeight,
        useKg: retrievalConfig.useKg,
      },
      {
        onStage(data) {
          assistantMsg.stage = data.stage || ''
          if (data.datasetCount) assistantMsg.datasetCount = data.datasetCount
        },
        onCitations(data) {
          assistantMsg.citations = data.citations || []
          assistantMsg.docAggs = data.docAggs || []
          assistantMsg.retrievalMs = Number(data.retrievalMs || 0)
          if (assistantMsg.citations.length > 0 && !isCompactInspector.value) {
            inspectorOpen.value = true
          }
          scrollToBottom()
        },
        onThinking(delta) {
          assistantMsg.thinking += delta
          scrollToBottom()
        },
        onDelta(delta) {
          assistantMsg.content += delta
          scrollToBottom()
        },
        onDone(data) {
          assistantMsg.streaming = false
          assistantMsg.stage = ''
          if (data.usage) assistantMsg.usage = data.usage
          if (data.elapsedMs) assistantMsg.elapsedMs = data.elapsedMs
          if (data.retrievalMs) assistantMsg.retrievalMs = data.retrievalMs
          if (data.modelName) assistantMsg.modelName = data.modelName
          saveSessionsToStorage()
          scrollToBottom()
        },
        onError(message) {
          assistantMsg.streaming = false
          assistantMsg.stage = ''
          assistantMsg.error = message
          saveSessionsToStorage()
        },
      },
      activeAbortController.signal
    )
  } catch (error) {
    if (error?.name !== 'AbortError') {
      assistantMsg.error = extractErrorMessage(error, t('plugin.ai:knowledgeChat.streamFailed'))
    }
  } finally {
    assistantMsg.streaming = false
    assistantMsg.stage = ''
    streaming.value = false
    activeAbortController = null
    session.updatedAt = Date.now()
    saveSessionsToStorage()
  }
}

watch(
  () => userStore.id,
  () => {
    loadSessionsFromStorage()
    ensureActiveSession()
  }
)

onMounted(async () => {
  measureLayout()
  window.addEventListener('resize', measureLayout)
  loadSessionsFromStorage()
  await fetchOptions()
})

onActivated(() => {
  fetchOptions()
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', measureLayout)
  stopStreaming()
})
</script>

<style scoped>
.kbc-page {
  display: flex;
  width: 100%;
  min-height: 540px;
  background: var(--kb-canvas);
  overflow: hidden;
}

.kbc-main {
  flex: 1;
  min-width: 0;
  height: 100%;
  display: flex;
  flex-direction: column;
  background: var(--kb-canvas);
}

.kbc-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  height: 54px;
  padding: 0 20px;
  border-bottom: 1px solid var(--kb-border);
  background: var(--kb-surface);
  flex-shrink: 0;
}

.kbc-header__left {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.kbc-header__title {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--kb-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kbc-header__right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.kbc-model-select {
  width: 210px;
}

.kbc-model-opt {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.kbc-model-opt__provider {
  font-size: 11px;
  color: var(--kb-muted);
}

.kbc-header-badge {
  margin-left: 5px;
  padding: 0 5px;
  border-radius: var(--kb-radius-pill);
  background: var(--kb-accent-soft);
  color: var(--kb-accent);
  font-size: 11px;
  font-weight: 600;
}

.kbc-params-popover {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.kbc-param-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: 12.5px;
}

.kbc-param-col {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.kbc-param-label {
  color: var(--kb-ink-secondary);
}

.kbc-selected-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 20px;
  border-bottom: 1px solid var(--kb-border);
  background: var(--kb-fill-subtle);
  min-height: 40px;
  flex-wrap: wrap;
}

.kbc-selected-bar__label {
  font-size: 12px;
  font-weight: 600;
  color: var(--kb-muted);
  flex-shrink: 0;
}

.kbc-selected-bar__chips {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  flex: 1;
  min-width: 0;
}

.kbc-kb-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 8px;
  border-radius: var(--kb-radius-pill);
  border: 1px solid var(--kb-accent-border);
  background: var(--kb-accent-soft);
  color: var(--kb-accent);
  font-size: 12px;
  font-weight: 500;
}

.kbc-kb-chip__name {
  max-width: 160px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kbc-kb-chip__remove {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  border: none;
  background: transparent;
  color: inherit;
  cursor: pointer;
  opacity: 0.7;
}

.kbc-kb-chip__remove:hover:not(:disabled) {
  opacity: 1;
}

.kbc-selected-bar__empty {
  font-size: 12.5px;
  color: var(--kb-warning);
}

.kbc-error-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 8px 20px;
  background: var(--kb-danger-soft);
  border-bottom: 1px solid color-mix(in srgb, var(--kb-danger) 30%, var(--kb-border));
  color: var(--kb-danger);
  font-size: 12.5px;
}

.kbc-error-banner__msg,
.kbc-error-banner__actions {
  display: flex;
  align-items: center;
  gap: 6px;
}

.kbc-thread {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 22px 24px;
}

.kbc-thread__inner {
  max-width: 820px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.kbc-empty-stage {
  max-width: 560px;
  margin: 36px auto 0;
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
}

.kbc-empty-stage__icon {
  color: var(--kb-accent);
}

.kbc-empty-stage__title {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
  color: var(--kb-text);
  letter-spacing: -0.02em;
}

.kbc-empty-stage__desc {
  margin: 0 0 8px;
  font-size: 13.5px;
  color: var(--kb-muted);
  line-height: 1.6;
}

.kbc-empty-warning {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  border-radius: var(--kb-radius-sm);
  border: 1px solid var(--kb-border-strong);
  background: var(--kb-warning-soft);
  color: var(--kb-warning);
  font-size: 12.5px;
}

.kbc-starters {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 8px;
}

.kbc-starter-btn {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  padding: 11px 14px;
  border-radius: var(--kb-radius-sm);
  border: 1px solid var(--kb-border);
  background: var(--kb-surface);
  color: var(--kb-ink-secondary);
  font-size: 13px;
  text-align: left;
  cursor: pointer;
  transition:
    border-color 140ms var(--kb-ease),
    background-color 140ms var(--kb-ease);
}

.kbc-starter-btn:hover:not(:disabled) {
  border-color: var(--kb-accent-border);
  background: var(--kb-accent-soft);
  color: var(--kb-text);
}

.kbc-starter-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.kbc-composer-wrap {
  padding: 12px 24px 16px;
  border-top: 1px solid var(--kb-border);
  background: var(--kb-canvas);
}

.kbc-composer {
  max-width: 820px;
  margin: 0 auto;
  border: 1px solid var(--kb-border-strong);
  border-radius: var(--kb-radius-md);
  background: var(--kb-surface);
  box-shadow: var(--kb-shadow-xs);
  padding: 10px 14px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  transition:
    border-color 150ms var(--kb-ease),
    box-shadow 150ms var(--kb-ease);
}

.kbc-composer:focus-within {
  border-color: var(--kb-accent);
  box-shadow: 0 0 0 3px var(--kb-focus-ring);
}

.kbc-composer__input {
  width: 100%;
  border: none;
  outline: none;
  resize: none;
  background: transparent;
  color: var(--kb-text);
  font-family: inherit;
  font-size: 14px;
  line-height: 1.55;
  min-height: 44px;
  max-height: 160px;
}

.kbc-composer__input::placeholder {
  color: var(--kb-muted);
}

.kbc-composer__bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.kbc-composer__hint {
  font-size: 12px;
  color: var(--kb-muted);
}

.kbc-composer__actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

@media (max-width: 767px) {
  .kbc-header {
    padding: 0 12px;
  }

  .kbc-model-select {
    width: 142px;
  }

  .kbc-hide-xs {
    display: none;
  }

  .kbc-selected-bar,
  .kbc-thread,
  .kbc-composer-wrap {
    padding-left: 14px;
    padding-right: 14px;
  }
}
</style>
