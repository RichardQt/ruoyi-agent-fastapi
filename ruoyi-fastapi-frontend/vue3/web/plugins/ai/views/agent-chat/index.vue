<template>
  <div
    ref="rootRef"
    class="agent-chat-page agent-chat-theme"
    :style="workbenchStyle"
  >
    <div
      v-if="isRailInline"
      :class="['agent-chat-page__rail-shell', { 'is-collapsed': railCollapsed }]"
      :aria-hidden="railCollapsed"
      :inert="railCollapsed || undefined"
    >
      <SessionRail
        class="agent-chat-page__rail"
        :sessions="sessions"
        :current-session-id="currentSessionId"
        :loading="booting"
        :online="serviceOnline"
        :display-title="displayTitle"
        @new="handleNewChat"
        @select="handleSelectSession"
        @rename="handleRename"
        @delete="deleteSession"
        @collapse="collapseRail"
      />
    </div>

    <main class="agent-chat-page__main">
      <ChatHeader
        :agent-name="agentName"
        :status="status"
        :session-title="sessionTitle"
        :has-session="Boolean(currentSession)"
        :streaming="streaming"
        :model-code="currentModelCode"
        :model-provider="modelProvider"
        :models="usableModels"
        :selected-model-id="selectedModelId"
        :session-model-id="currentSessionModelId"
        :sync-error="currentModelSyncError"
        :permission-mode="activePermissionMode"
        :rail-visible="isRailVisible"
        :inspector-visible="isInspectorVisible"
        :resource-count="workspaceResourceCount"
        @select-model="handleSelectModel"
        @toggle-rail="toggleRail"
        @new-chat="handleNewChat"
        @toggle-inspector="toggleInspector"
        @open-agent-settings="agentSettingsOpen = true"
        @session-command="handleHeaderCommand"
      />

      <ChatErrorBanner
        :message="error"
        :reconnecting="reconnecting"
        @retry="handleBannerRetry"
        @dismiss="error = ''"
      />

      <div
        ref="scrollRef"
        class="agent-chat-page__thread"
        role="log"
        aria-live="polite"
        :aria-busy="streaming"
        @scroll="onScroll"
      >
        <div :class="['thread-inner', { 'is-empty': showEmpty || showLoading }]">
          <div
            v-if="showLoading"
            class="thread-skeleton"
            aria-hidden="true"
          >
            <div class="skeleton-row is-user">
              <span class="skeleton-bubble" />
            </div>
            <div class="skeleton-row">
              <span class="skeleton-avatar" />
              <div class="skeleton-lines">
                <span style="width: 72%" />
                <span style="width: 92%" />
                <span style="width: 54%" />
              </div>
            </div>
            <div class="skeleton-row">
              <span class="skeleton-avatar" />
              <div class="skeleton-lines">
                <span style="width: 64%" />
                <span style="width: 84%" />
              </div>
            </div>
          </div>

          <ChatEmptyState
            v-else-if="showEmpty"
            :online="serviceOnline"
            :has-models="hasModels"
            :agent-name="agentName"
            @retry="handleBannerRetry"
            @suggest="handleSuggest"
          />

          <ChatMessageList
            v-else
            :messages="messages"
            :waiting-for-reply="streaming"
            :agent-name="agentName"
          />
        </div>
      </div>

      <Transition name="fade-up">
        <button
          v-if="!atBottom && messages.length"
          type="button"
          class="scroll-bottom"
          :aria-label="t('plugin.ai:agentChat.scrollBottom')"
          @click="scrollToBottom('smooth', true)"
        >
          <el-icon><ArrowDown /></el-icon>
        </button>
      </Transition>

      <div class="agent-chat-page__composer">
        <div class="composer-inner">
          <ChatComposer
            ref="composerRef"
            v-model="draft"
            :disabled="composerDisabled || (!hasModels && !currentSession)"
            :streaming="streaming"
            :sending="sending"
            :stopping="stopping"
            :awaiting-confirm="awaitingConfirm"
            :placeholder="composerPlaceholder"
            @send="handleSend"
            @stop="stop"
            @review="confirmOpen = true"
          />
        </div>
      </div>
    </main>

    <div
      v-if="isInspectorInline"
      :class="['agent-chat-page__inspector-shell', { 'is-collapsed': inspectorCollapsed }]"
      :aria-hidden="inspectorCollapsed"
      :inert="inspectorCollapsed || undefined"
    >
      <ChatInspector
        class="agent-chat-page__inspector"
        :message="lastAssistant"
        :model-code="currentModelCode"
        :agent-name="agentName"
        :online="serviceOnline"
        :has-session="Boolean(currentSession)"
        :current-session="currentSession"
        :permission-mode="activePermissionMode"
        :sync-issues="modelSyncIssues"
        :syncing="syncingModels"
        :workspace-mcps="workspaceMcps"
        :workspace-mcps-loading="workspaceMcpsLoading"
        :workspace-skills="workspaceSkills"
        :workspace-skills-loading="workspaceSkillsLoading"
        :workspace-dir="workspaceDir"
        :workspace-dir-loading="workspaceDirLoading"
        @close="collapseInspector"
        @focus-block="scrollToBlock"
        @sync="handleSync"
        @change-permission="switchPermissionMode"
        @open-mcp-dialog="mcpDialogOpen = true"
        @remove-mcp="handleRemoveMcp"
        @refresh-mcps="handleRefreshMcps"
        @open-skill-dialog="skillDialogOpen = true"
        @remove-skill="handleRemoveSkill"
        @refresh-skills="handleRefreshSkills"
        @browse-dir="handleBrowseDir"
        @preview-file="handlePreviewFile"
      />
    </div>

    <Teleport to="body">
      <Transition name="drawer">
        <div
          v-if="!isRailInline && railOpen"
          class="drawer-layer is-rail agent-chat-theme"
          @click.self="railOpen = false"
        >
          <div
            class="drawer-panel is-rail"
            role="dialog"
            aria-modal="true"
          >
            <SessionRail
              :sessions="sessions"
              :current-session-id="currentSessionId"
              :loading="booting"
              :online="serviceOnline"
              :display-title="displayTitle"
              @new="handleNewChat"
              @select="handleSelectSession"
              @rename="handleRename"
              @delete="deleteSession"
              @collapse="railOpen = false"
            />
          </div>
        </div>
      </Transition>

      <Transition name="drawer">
        <div
          v-if="!isInspectorInline && inspectorOpen"
          class="drawer-layer is-inspector agent-chat-theme"
          @click.self="inspectorOpen = false"
        >
          <div
            class="drawer-panel is-inspector"
            role="dialog"
            aria-modal="true"
          >
            <ChatInspector
              :message="lastAssistant"
              :model-code="currentModelCode"
              :agent-name="agentName"
              :online="serviceOnline"
              :has-session="Boolean(currentSession)"
              :current-session="currentSession"
              :permission-mode="activePermissionMode"
              :sync-issues="modelSyncIssues"
              :syncing="syncingModels"
              :workspace-mcps="workspaceMcps"
              :workspace-mcps-loading="workspaceMcpsLoading"
              :workspace-skills="workspaceSkills"
              :workspace-skills-loading="workspaceSkillsLoading"
              :workspace-dir="workspaceDir"
              :workspace-dir-loading="workspaceDirLoading"
              @close="inspectorOpen = false"
              @focus-block="handleDrawerFocusBlock"
              @sync="handleSync"
              @change-permission="switchPermissionMode"
              @open-mcp-dialog="mcpDialogOpen = true"
              @remove-mcp="handleRemoveMcp"
              @refresh-mcps="handleRefreshMcps"
              @open-skill-dialog="skillDialogOpen = true"
              @remove-skill="handleRemoveSkill"
              @refresh-skills="handleRefreshSkills"
              @browse-dir="handleBrowseDir"
              @preview-file="handlePreviewFile"
            />
          </div>
        </div>
      </Transition>
    </Teleport>

    <HitlConfirmDialog
      v-model="confirmOpen"
      :pending="pendingConfirm"
      :busy="confirmBusy"
      @submit="handleConfirmSubmit"
    />

    <AgentSettingsDialog
      v-model="agentSettingsOpen"
      :agent="agent"
      :busy="agentSettingsBusy"
      @save="handleSaveAgentSettings"
    />

    <McpManageDialog
      v-model="mcpDialogOpen"
      :has-session="Boolean(currentSession)"
      :present-names="workspaceMcpNames"
      :library="mcpLibrary"
      :library-loading="mcpLibraryLoading"
      :on-add-manual="addMcpsToWorkspace"
      :on-attach-library="attachMcpsFromLibrary"
      :on-update-library="updateLibraryMcp"
      :on-delete-library="deleteLibraryMcp"
      @refresh-library="refreshMcpLibrary"
    />

    <SkillManageDialog
      v-model="skillDialogOpen"
      :has-session="Boolean(currentSession)"
      :present-names="workspaceSkillNames"
      :library="skillLibrary"
      :library-loading="skillLibraryLoading"
      :on-upload-folder="uploadSkillFolder"
      :on-attach-library="attachSkillsFromLibrary"
      :on-delete-library="deleteLibrarySkill"
      @refresh-library="refreshSkillLibrary"
    />

    <WorkspaceFileDialog
      v-model="filePreviewOpen"
      :file="previewedFile"
      :loading="filePreviewLoading"
    />
  </div>
</template>

<script setup>
import {
  computed,
  nextTick,
  onActivated,
  onBeforeUnmount,
  onDeactivated,
  onMounted,
  ref,
  watch,
} from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ArrowDown } from '@element-plus/icons-vue'
import { t } from '../../i18n'
import { useAgentChat } from '../../composables/agent/useAgentChat'
import { useChatScroll } from '../../composables/agent/useChatScroll'
import AgentSettingsDialog from './components/AgentSettingsDialog.vue'
import ChatComposer from './components/ChatComposer.vue'
import ChatEmptyState from './components/ChatEmptyState.vue'
import ChatErrorBanner from './components/ChatErrorBanner.vue'
import ChatHeader from './components/ChatHeader.vue'
import ChatInspector from './components/ChatInspector.vue'
import ChatMessageList from './components/ChatMessageList.vue'
import HitlConfirmDialog from './components/HitlConfirmDialog.vue'
import McpManageDialog from './components/McpManageDialog.vue'
import SessionRail from './components/SessionRail.vue'
import SkillManageDialog from './components/SkillManageDialog.vue'
import WorkspaceFileDialog from './components/WorkspaceFileDialog.vue'
import './theme.css'

defineOptions({ name: 'AgentChat' })

const RAIL_STORAGE_KEY = 'ruoyi.ai.agentChat.railCollapsed'
const INSPECTOR_STORAGE_KEY = 'ruoyi.ai.agentChat.inspectorCollapsed'

const readStoredBool = (key, fallback) => {
  try {
    const raw = window.localStorage.getItem(key)
    if (raw === 'true') {
      return true
    }
    if (raw === 'false') {
      return false
    }
  } catch {
    // 忽略隐私模式或存储受限错误。
  }
  return fallback
}

const writeStoredBool = (key, value) => {
  try {
    window.localStorage.setItem(key, value ? 'true' : 'false')
  } catch {
    // 忽略。
  }
}

const {
  agent,
  usableModels,
  modelSyncIssues,
  sessions,
  currentSession,
  currentSessionModelId,
  activePermissionMode,
  selectedModelId,
  currentModel,
  currentModelCode,
  lastAssistant,
  pendingConfirm,
  messages,
  booting,
  historyLoading,
  serviceOnline,
  status,
  streaming,
  sending,
  awaitingConfirm,
  stopping,
  reconnecting,
  scrollTick,
  error,
  draft,
  workspaceMcps,
  workspaceMcpsLoading,
  workspaceSkills,
  workspaceSkillsLoading,
  mcpLibrary,
  mcpLibraryLoading,
  skillLibrary,
  skillLibraryLoading,
  workspaceDir,
  workspaceDirLoading,
  bootstrap,
  activate,
  newChat,
  openSession,
  send,
  stop,
  confirmTools,
  renameSession,
  deleteSession,
  switchSessionModel,
  switchPermissionMode,
  saveAgentProfile,
  syncModels,
  refreshWorkspaceMcps,
  refreshWorkspaceSkills,
  refreshMcpLibrary,
  refreshSkillLibrary,
  browseWorkspaceDir,
  previewWorkspaceFile,
  addMcpsToWorkspace,
  attachMcpsFromLibrary,
  detachWorkspaceMcp,
  updateLibraryMcp,
  deleteLibraryMcp,
  uploadSkillFolder,
  attachSkillsFromLibrary,
  detachWorkspaceSkill,
  deleteLibrarySkill,
  retryConnection,
  displayTitle,
  dispose,
} = useAgentChat()

const {
  containerRef: scrollRef,
  atBottom,
  onScroll,
  scrollToBottom,
  scrollToBlock,
  reset: resetScroll,
} = useChatScroll()

const initialViewport = typeof window !== 'undefined' ? window.innerWidth : 1440
const rootRef = ref(null)
const composerRef = ref(null)
const workbenchHeight = ref(0)
const viewportWidth = ref(initialViewport)
const railCollapsed = ref(readStoredBool(RAIL_STORAGE_KEY, false))
const inspectorCollapsed = ref(readStoredBool(INSPECTOR_STORAGE_KEY, initialViewport < 1440))
const railOpen = ref(false)
const inspectorOpen = ref(false)
const confirmOpen = ref(false)
const confirmBusy = ref(false)
const syncingModels = ref(false)
const agentSettingsOpen = ref(false)
const agentSettingsBusy = ref(false)
const mcpDialogOpen = ref(false)
const skillDialogOpen = ref(false)
const filePreviewOpen = ref(false)
const filePreviewLoading = ref(false)
const previewedFile = ref(null)
let savedBodyOverflow = null
let resizeObserver = null
let hostMain = null

const isRailInline = computed(() => viewportWidth.value >= 992)
const isInspectorInline = computed(() => viewportWidth.value >= 1280)
const isRailVisible = computed(() =>
  isRailInline.value ? !railCollapsed.value : railOpen.value
)
const isInspectorVisible = computed(() =>
  isInspectorInline.value ? !inspectorCollapsed.value : inspectorOpen.value
)
const workspaceResourceCount = computed(
  () => workspaceMcps.value.length + workspaceSkills.value.length
)

const agentName = computed(() => agent.name || t('plugin.ai:agentChat.defaultAgentName'))
const currentSessionId = computed(() => currentSession.value?.sessionId || '')
const sessionTitle = computed(() =>
  currentSession.value ? displayTitle(currentSession.value) : ''
)
const modelProvider = computed(() => currentModel.value?.provider || '')
const currentModelSyncError = computed(() =>
  currentModel.value && ['2', '3'].includes(String(currentModel.value.syncStatus))
    ? currentModel.value.syncMessage || t('plugin.ai:agentChat.modelSyncFailed')
    : ''
)
const workspaceMcpNames = computed(() => workspaceMcps.value.map((m) => m.name))
const workspaceSkillNames = computed(() => workspaceSkills.value.map((s) => s.name))
const hasModels = computed(() => usableModels.value.length > 0)
const showLoading = computed(() => booting.value || historyLoading.value)
const showEmpty = computed(() => !showLoading.value && messages.value.length === 0)
const composerDisabled = computed(
  () => booting.value || !serviceOnline.value || awaitingConfirm.value
)
const composerPlaceholder = computed(() => {
  if (!serviceOnline.value) {
    return t('plugin.ai:agentChat.placeholderOffline')
  }
  if (!hasModels.value && !currentSession.value) {
    return t('plugin.ai:agentChat.placeholderNoModel')
  }
  return t('plugin.ai:agentChat.composerPlaceholder')
})
const workbenchStyle = computed(() =>
  workbenchHeight.value ? { height: `${workbenchHeight.value}px` } : undefined
)

const toggleRail = () => {
  if (isRailInline.value) {
    railCollapsed.value = !railCollapsed.value
    writeStoredBool(RAIL_STORAGE_KEY, railCollapsed.value)
  } else {
    railOpen.value = !railOpen.value
  }
}

const collapseRail = () => {
  if (isRailInline.value) {
    railCollapsed.value = true
    writeStoredBool(RAIL_STORAGE_KEY, true)
  } else {
    railOpen.value = false
  }
}

const toggleInspector = () => {
  if (isInspectorInline.value) {
    inspectorCollapsed.value = !inspectorCollapsed.value
    writeStoredBool(INSPECTOR_STORAGE_KEY, inspectorCollapsed.value)
  } else {
    inspectorOpen.value = !inspectorOpen.value
  }
}

const collapseInspector = () => {
  if (isInspectorInline.value) {
    inspectorCollapsed.value = true
    writeStoredBool(INSPECTOR_STORAGE_KEY, true)
  } else {
    inspectorOpen.value = false
  }
}

const measure = () => {
  if (typeof window !== 'undefined') {
    viewportWidth.value = window.innerWidth
  }
  const root = rootRef.value
  if (!root) {
    return
  }
  const main = root.closest('.app-main')
  if (!main) {
    workbenchHeight.value = 0
    return
  }
  const rect = main.getBoundingClientRect()
  const copyright = main.querySelector('.copyright')
  const footerHeight = copyright ? Math.round(copyright.getBoundingClientRect().height) : 0
  workbenchHeight.value = Math.max(420, Math.round(window.innerHeight - rect.top - footerHeight))
}

const focusComposer = () => {
  if (window.innerWidth <= 768) {
    return
  }
  composerRef.value?.focus?.()
}

const handleNewChat = () => {
  railOpen.value = false
  newChat()
  nextTick(() => {
    resetScroll()
    focusComposer()
  })
}

const handleSelectSession = async (session) => {
  railOpen.value = false
  await openSession(session)
  nextTick(() => resetScroll())
}

const handleSelectModel = async (modelId) => {
  await switchSessionModel(modelId)
}

const handleSuggest = (text) => {
  draft.value = text
  nextTick(() => focusComposer())
}

const handleSend = async () => {
  const text = draft.value
  if (!text.trim() || sending.value) {
    return
  }
  const sendPromise = send(text)
  if (!draft.value) {
    await nextTick()
    scrollToBottom('smooth', true)
    focusComposer()
  }
  await sendPromise
}

const handleRename = async (session) => {
  if (!session) {
    return
  }
  try {
    const { value } = await ElMessageBox.prompt(
      t('plugin.ai:agentChat.renamePlaceholder'),
      t('plugin.ai:agentChat.renameTitle'),
      {
        inputValue: displayTitle(session),
        confirmButtonText: t('plugin.ai:agentChat.confirm'),
        cancelButtonText: t('plugin.ai:agentChat.cancel'),
        inputValidator: (input) => Boolean(input && input.trim()),
      }
    )
    await renameSession(session, value)
  } catch {
    // 用户取消。
  }
}

const handleHeaderCommand = (command) => {
  const session = currentSession.value
  if (!session) {
    return
  }
  if (command === 'rename') {
    handleRename(session)
  } else if (command === 'perm-default') {
    switchPermissionMode('default')
  } else if (command === 'perm-explore') {
    switchPermissionMode('explore')
  } else if (command === 'delete') {
    deleteSession(session)
  }
}

const handleSaveAgentSettings = async (payload) => {
  agentSettingsBusy.value = true
  try {
    await saveAgentProfile(payload)
    agentSettingsOpen.value = false
  } catch (err) {
    error.value = err?.message || t('plugin.ai:agentChat.agentSaveFailed')
  } finally {
    agentSettingsBusy.value = false
  }
}

const handleRefreshMcps = async () => {
  try {
    await refreshWorkspaceMcps()
  } catch {
    // 全局拦截器已给出错误提示。
  }
}

const handleRemoveMcp = async (name) => {
  try {
    await detachWorkspaceMcp(name)
    ElMessage.success(t('plugin.ai:agentChat.mcpRemoved'))
  } catch {
    // 忽略。
  }
}

const handleRefreshSkills = async () => {
  try {
    await refreshWorkspaceSkills()
  } catch {
    // 忽略。
  }
}

const handleRemoveSkill = async (name) => {
  try {
    await detachWorkspaceSkill(name)
    ElMessage.success(t('plugin.ai:agentChat.skillRemoved'))
  } catch {
    // 忽略。
  }
}

const handleBrowseDir = async (path) => {
  try {
    await browseWorkspaceDir(path)
  } catch (err) {
    error.value = err?.message || t('plugin.ai:agentChat.filesBrowseFailed')
  }
}

const handlePreviewFile = async (path) => {
  previewedFile.value = { path, text: '', revision: '' }
  filePreviewOpen.value = true
  filePreviewLoading.value = true
  try {
    const data = await previewWorkspaceFile(path)
    previewedFile.value = data || { path, text: '', revision: '' }
  } catch (err) {
    filePreviewOpen.value = false
    error.value = err?.message || t('plugin.ai:agentChat.filesPreviewFailed')
  } finally {
    filePreviewLoading.value = false
  }
}

const handleBannerRetry = async () => {
  error.value = ''
  await retryConnection()
}

const handleConfirmSubmit = async (decisions) => {
  confirmBusy.value = true
  try {
    const accepted = await confirmTools(decisions)
    if (accepted) {
      confirmOpen.value = false
      await nextTick()
      scrollToBottom('smooth', true)
    }
  } finally {
    confirmBusy.value = false
  }
}

const handleSync = async () => {
  syncingModels.value = true
  try {
    await syncModels()
  } finally {
    syncingModels.value = false
  }
}

const handleDrawerFocusBlock = (blockId) => {
  inspectorOpen.value = false
  nextTick(() => scrollToBlock(blockId))
}

const restoreBodyOverflow = () => {
  if (savedBodyOverflow !== null) {
    document.body.style.overflow = savedBodyOverflow
    savedBodyOverflow = null
  }
}

const syncBodyLock = () => {
  const shouldLock =
    (!isRailInline.value && railOpen.value) || (!isInspectorInline.value && inspectorOpen.value)
  if (shouldLock && savedBodyOverflow === null) {
    savedBodyOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
  } else if (!shouldLock) {
    restoreBodyOverflow()
  }
}

watch([railOpen, inspectorOpen, isRailInline, isInspectorInline], () => {
  if (isRailInline.value && railOpen.value) {
    railOpen.value = false
  }
  if (isInspectorInline.value && inspectorOpen.value) {
    inspectorOpen.value = false
  }
  syncBodyLock()
})

watch(pendingConfirm, (pending) => {
  if (pending) {
    confirmOpen.value = true
  } else {
    confirmOpen.value = false
  }
})

watch(
  [booting, historyLoading],
  ([isBooting, isLoading]) => {
    if (!isBooting && !isLoading) {
      nextTick(() => {
        measure()
        resetScroll()
      })
    }
  },
  { immediate: true }
)

watch(
  () => scrollTick.value,
  () => {
    scrollToBottom('auto')
  }
)

const onEscape = (event) => {
  if (event.key !== 'Escape') {
    return
  }
  if (railOpen.value) {
    railOpen.value = false
  } else if (inspectorOpen.value) {
    inspectorOpen.value = false
  }
}

onMounted(() => {
  measure()
  window.addEventListener('resize', measure)
  window.addEventListener('keydown', onEscape)
  hostMain = rootRef.value?.closest('.app-main') || null
  if (hostMain) {
    hostMain.classList.add('agent-chat-host')
  }
  if (hostMain && typeof ResizeObserver !== 'undefined') {
    resizeObserver = new ResizeObserver(() => measure())
    resizeObserver.observe(hostMain)
  }
  bootstrap().then(() => {
    nextTick(() => {
      measure()
      if (!messages.value.length) {
        focusComposer()
      }
    })
  })
})

onActivated(() => {
  hostMain?.classList.add('agent-chat-host')
  measure()
  activate()
  nextTick(() => scrollToBottom('auto', true))
})

onDeactivated(() => {
  railOpen.value = false
  inspectorOpen.value = false
  restoreBodyOverflow()
  hostMain?.classList.remove('agent-chat-host')
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', measure)
  window.removeEventListener('keydown', onEscape)
  resizeObserver?.disconnect()
  resizeObserver = null
  hostMain?.classList.remove('agent-chat-host')
  hostMain = null
  restoreBodyOverflow()
  dispose()
})
</script>

<style scoped>
.agent-chat-page {
  display: flex;
  width: auto;
  height: calc(100dvh - 84px);
  min-height: 420px;
  overflow: hidden;
  background: var(--chat-canvas);
  color: var(--chat-text);
}

.agent-chat-page__rail-shell {
  flex: none;
  width: var(--chat-rail-width);
  height: 100%;
  overflow: hidden;
  transition:
    width var(--chat-m-panel) var(--chat-ease),
    opacity var(--chat-m-in) ease;
}

.agent-chat-page__rail-shell.is-collapsed {
  width: 0;
  opacity: 0;
  pointer-events: none;
}

.agent-chat-page__rail {
  flex: none;
}

.agent-chat-page__main {
  position: relative;
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
  height: 100%;
  background: var(--chat-canvas);
}

.agent-chat-page__inspector-shell {
  flex: none;
  width: var(--chat-inspector-width);
  height: 100%;
  overflow: hidden;
  transition:
    width var(--chat-m-panel) var(--chat-ease),
    opacity var(--chat-m-in) ease;
}

.agent-chat-page__inspector-shell.is-collapsed {
  width: 0;
  opacity: 0;
  pointer-events: none;
}

.agent-chat-page__inspector {
  flex: none;
}

.agent-chat-page__thread {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-gutter: stable;
}

.thread-inner {
  display: flex;
  width: 100%;
  max-width: var(--chat-content-max);
  min-height: 100%;
  flex-direction: column;
  margin: 0 auto;
  padding: 28px var(--chat-gutter) 24px;
}

.thread-inner.is-empty {
  justify-content: center;
}

.agent-chat-page__composer {
  position: relative;
  flex: none;
  padding: 6px var(--chat-gutter) 18px;
  background: var(--chat-canvas);
}

.agent-chat-page__composer::before {
  position: absolute;
  top: -28px;
  right: 0;
  left: 0;
  height: 28px;
  background: linear-gradient(to bottom, transparent, var(--chat-canvas));
  content: '';
  pointer-events: none;
}

.composer-inner {
  max-width: var(--chat-content-max);
  margin: 0 auto;
}

.scroll-bottom {
  position: absolute;
  bottom: 126px;
  left: 50%;
  z-index: 2;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  padding: 0;
  border: 1px solid var(--chat-border-strong);
  border-radius: var(--chat-radius-pill);
  background: var(--chat-surface);
  box-shadow: var(--chat-shadow-sm), var(--chat-inner-highlight);
  color: var(--chat-muted);
  cursor: pointer;
  outline: none;
  transform: translateX(-50%);
  transition:
    border-color var(--chat-m-out) var(--chat-ease),
    color var(--chat-m-out) var(--chat-ease),
    box-shadow var(--chat-m-out) var(--chat-ease),
    transform var(--chat-m-press) var(--chat-ease);
}

@media (hover: hover) and (pointer: fine) {
  .scroll-bottom:hover {
    border-color: var(--chat-accent-border);
    box-shadow: var(--chat-shadow-md), var(--chat-inner-highlight);
    color: var(--chat-text);
    transform: translate(-50%, var(--chat-lift));
  }
}

.scroll-bottom:active {
  transform: translate(-50%, 1px) scale(0.96);
}

.scroll-bottom:focus-visible {
  border-color: var(--chat-accent-border);
  box-shadow: 0 0 0 3px var(--chat-focus-ring);
}

.fade-up-enter-active,
.fade-up-leave-active {
  transition:
    opacity var(--chat-m-in) ease,
    transform var(--chat-m-in) var(--chat-ease);
}

.fade-up-enter-from,
.fade-up-leave-to {
  opacity: 0;
  transform: translate(-50%, 6px);
}

.thread-skeleton {
  display: flex;
  flex-direction: column;
  gap: 26px;
  padding-top: 8px;
}

.skeleton-row {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}

.skeleton-row.is-user {
  justify-content: flex-end;
}

.skeleton-avatar {
  width: 30px;
  height: 30px;
  flex: none;
  border-radius: var(--chat-radius-sm);
  background: var(--chat-fill);
  animation: skeleton-pulse 1.4s ease-in-out infinite;
}

.skeleton-lines {
  display: flex;
  width: 70%;
  flex-direction: column;
  gap: 9px;
  padding-top: 5px;
}

.skeleton-lines span,
.skeleton-bubble {
  height: 10px;
  border-radius: var(--chat-radius-xs);
  background: linear-gradient(
    90deg,
    var(--chat-fill) 25%,
    var(--chat-border) 37%,
    var(--chat-fill) 63%
  );
  background-size: 400% 100%;
  animation: skeleton-shimmer 1.4s ease infinite;
}

.skeleton-bubble {
  width: 38%;
  height: 42px;
  border-radius: var(--chat-radius-lg);
}

.drawer-layer {
  position: fixed;
  inset: 0;
  z-index: 3000;
  display: flex;
  background: rgba(15, 23, 42, 0.36);
  backdrop-filter: blur(2px);
}

.drawer-layer.is-rail {
  justify-content: flex-start;
}

.drawer-layer.is-inspector {
  justify-content: flex-end;
}

.drawer-panel {
  position: relative;
  display: flex;
  height: 100%;
  background: var(--chat-rail);
  box-shadow: var(--chat-shadow-md);
}

.drawer-panel.is-rail {
  width: min(280px, 86vw);
}

.drawer-panel.is-inspector {
  width: min(368px, 92vw);
}

.drawer-panel :deep(.session-rail),
.drawer-panel :deep(.chat-inspector) {
  width: 100%;
  height: 100%;
  border: 0;
}

.drawer-enter-active,
.drawer-leave-active {
  transition: opacity var(--chat-m-panel) ease;
}

.drawer-enter-active .drawer-panel,
.drawer-leave-active .drawer-panel {
  transition: transform var(--chat-m-panel) var(--chat-ease);
}

.drawer-enter-from,
.drawer-leave-to {
  opacity: 0;
}

.drawer-enter-from .is-rail,
.drawer-leave-to .is-rail {
  transform: translateX(-100%);
}

.drawer-enter-from .is-inspector,
.drawer-leave-to .is-inspector {
  transform: translateX(100%);
}

@keyframes skeleton-shimmer {
  0% {
    background-position: 100% 50%;
  }
  100% {
    background-position: 0 50%;
  }
}

@keyframes skeleton-pulse {
  0%,
  100% {
    opacity: 0.6;
  }
  50% {
    opacity: 1;
  }
}

:global(.app-main.agent-chat-host) {
  overflow: hidden;
}

@media (max-width: 1199px) and (min-width: 992px) {
  .agent-chat-page {
    --chat-rail-width: 244px;
  }
}

@media (max-width: 767px) {
  .agent-chat-page {
    min-height: 0;
    height: calc(100dvh - 50px);
  }

  .thread-inner {
    padding-top: 18px;
    padding-bottom: 14px;
  }

  .agent-chat-page__composer {
    padding-bottom: 12px;
  }

  .scroll-bottom {
    bottom: 94px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .agent-chat-page__rail-shell,
  .agent-chat-page__inspector-shell,
  .skeleton-lines span,
  .skeleton-bubble,
  .skeleton-avatar,
  .drawer-enter-active,
  .drawer-leave-active,
  .drawer-enter-active .drawer-panel,
  .drawer-leave-active .drawer-panel {
    animation: none;
    transition: none;
  }

  .scroll-bottom:hover,
  .scroll-bottom:active {
    transform: translateX(-50%);
  }
}
</style>
