import { computed, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { v4 as uuidv4 } from 'uuid'
import { checkPermi } from '@/utils/permission'
import { t } from '../../i18n'
import {
  addWorkspaceMcps,
  addWorkspaceMcpsFromLibrary,
  addWorkspaceSkillsFromLibrary,
  confirmAgentTools,
  createAgentSession,
  deleteAgentSession,
  getAgentHealth,
  getAgentMessages,
  interruptAgentSession,
  listAgentModels,
  listAgentSessions,
  listAgents,
  listMcpLibrary,
  listSkillLibrary,
  listWorkspaceDirectories,
  listWorkspaceMcps,
  listWorkspaceSkills,
  readWorkspaceText,
  removeMcpLibrary,
  removeSkillLibrary,
  removeWorkspaceMcp,
  removeWorkspaceSkill,
  sendAgentChat,
  syncAgentModels,
  updateAgentProfile,
  updateAgentSession,
  updateMcpLibrary,
  uploadWorkspaceSkill,
} from '../../api/agent'
import {
  applyAgentEvent,
  createChatState,
  createUserMessage,
  resolvePendingConfirm,
} from '../../utils/agent/chatEventReducer'
import { makeSessionTitle } from '../../utils/agent/format'
import { mapHistoryMessages } from '../../utils/agent/historyMapper'
import { useAgentStream } from './useAgentStream'

const UNSUPPORTED_MODEL_TYPES = new Set(['embedding', 'rerank', 'tts', 'asr'])
const SELECTED_MODEL_KEY = 'ai-agent-selected-model'

/**
 * 智能体对话与工作台状态编排。
 */
export function useAgentChat() {
  const agent = reactive({ id: '', name: '', systemPrompt: '', maxIters: 50 })
  const models = ref([])
  const sessions = ref([])
  const currentSession = ref(null)
  const selectedModelId = ref(null)
  const booting = ref(true)
  const historyLoading = ref(false)
  const serviceOnline = ref(false)
  const bootError = ref('')
  const phase = ref('idle')
  const sending = ref(false)
  const stopping = ref(false)
  const reconnecting = ref(false)
  const streamConnected = ref(false)
  const scrollTick = ref(0)
  const error = ref('')
  const draft = ref('')

  // 工作台扩展能力状态（MCP / Skill / 只读工作区文件）
  const workspaceMcps = ref([])
  const workspaceMcpsLoading = ref(false)
  const workspaceSkills = ref([])
  const workspaceSkillsLoading = ref(false)
  const mcpLibrary = ref([])
  const mcpLibraryLoading = ref(false)
  const skillLibrary = ref([])
  const skillLibraryLoading = ref(false)
  const workspaceDir = ref({ path: '', entries: [] })
  const workspaceDirLoading = ref(false)

  const chat = reactive(createChatState())
  const seenEventIds = new Set()
  let expectReply = false
  let openToken = 0
  let stopTimeout = null
  let sessionRefreshTimer = null

  const usableModels = computed(() =>
    models.value.filter(
      (model) =>
        model.status === '0' &&
        !UNSUPPORTED_MODEL_TYPES.has(String(model.modelType || '').toLowerCase()) &&
        model.syncStatus !== '2'
    )
  )

  const modelSyncIssues = computed(() =>
    models.value.filter(
      (model) =>
        !UNSUPPORTED_MODEL_TYPES.has(String(model.modelType || '').toLowerCase()) &&
        ['2', '3'].includes(String(model.syncStatus))
    )
  )

  const selectedModel = computed(
    () => usableModels.value.find((model) => model.modelId === selectedModelId.value) || null
  )

  const currentSessionModelId = computed(() => {
    const sess = currentSession.value
    if (!sess) {
      return selectedModelId.value
    }
    if (sess.modelId != null) {
      return sess.modelId
    }
    const matched = usableModels.value.find((model) => model.modelCode === sess.modelCode)
    return matched?.modelId ?? null
  })

  const currentModel = computed(() => {
    const targetId = currentSession.value ? currentSessionModelId.value : selectedModelId.value
    if (targetId != null) {
      const byId =
        usableModels.value.find((model) => model.modelId === targetId) ||
        models.value.find((model) => model.modelId === targetId)
      if (byId) {
        return byId
      }
    }
    const code = currentSession.value?.modelCode || selectedModel.value?.modelCode || ''
    return (
      usableModels.value.find((model) => model.modelCode === code) ||
      models.value.find((model) => model.modelCode === code) ||
      selectedModel.value
    )
  })

  const currentModelCode = computed(
    () =>
      (currentSession.value && currentModel.value?.modelCode) ||
      currentSession.value?.modelCode ||
      selectedModel.value?.modelCode ||
      ''
  )

  const activePermissionMode = computed(() => currentSession.value?.permissionMode || 'default')

  const lastAssistant = computed(() => {
    for (let index = chat.messages.length - 1; index >= 0; index -= 1) {
      if (chat.messages[index].role === 'assistant') {
        return chat.messages[index]
      }
    }
    return null
  })

  const pendingConfirm = computed(() => chat.pendingConfirm)

  const status = computed(() => {
    if (booting.value) {
      return 'booting'
    }
    if (!serviceOnline.value) {
      return 'offline'
    }
    if (chat.pendingConfirm) {
      return 'awaiting_confirm'
    }
    return phase.value
  })

  const streaming = computed(() => phase.value === 'streaming' || phase.value === 'connecting')
  const awaitingConfirm = computed(() => Boolean(chat.pendingConfirm))
  const canChat = computed(
    () => serviceOnline.value && (usableModels.value.length > 0 || Boolean(currentSession.value))
  )

  const displayTitle = (session) => {
    if (!session) {
      return ''
    }
    if (session.title) {
      return session.title
    }
    if (session.sessionId === currentSession.value?.sessionId) {
      const firstUser = chat.messages.find((message) => message.role === 'user')
      const text = firstUser?.blocks?.find((block) => block.kind === 'text')?.text
      if (text) {
        return makeSessionTitle(text)
      }
    }
    return t('plugin.ai:agentChat.untitled')
  }

  const touchSession = (sessionId, patch) => {
    const target = sessions.value.find((session) => session.sessionId === sessionId)
    if (target) {
      Object.assign(target, patch)
    }
    if (currentSession.value?.sessionId === sessionId) {
      Object.assign(currentSession.value, patch)
    }
  }

  const scheduleSessionRefresh = () => {
    if (sessionRefreshTimer) {
      clearTimeout(sessionRefreshTimer)
    }
    sessionRefreshTimer = setTimeout(() => {
      sessionRefreshTimer = null
      refreshSessions()
    }, 600)
  }

  const refreshSessions = async () => {
    try {
      const response = await listAgentSessions()
      const rows = Array.isArray(response.rows) ? response.rows : []
      sessions.value = rows
      if (currentSession.value) {
        const fresh = rows.find((row) => row.sessionId === currentSession.value.sessionId)
        if (fresh) {
          currentSession.value = { ...currentSession.value, ...fresh }
        }
      }
    } catch {
      // 会话列表刷新失败不影响当前对话，忽略即可。
    }
  }

  const refreshModels = async () => {
    const response = await listAgentModels()
    models.value = Array.isArray(response.rows) ? response.rows : []
    const pendingSync = models.value.filter(
      (model) => model.status === '0' && model.syncStatus === '1'
    )
    if (pendingSync.length && checkPermi(['ai:agent:sync'])) {
      try {
        await syncAgentModels({ modelIds: pendingSync.map((model) => model.modelId) })
        const refreshed = await listAgentModels()
        models.value = Array.isArray(refreshed.rows) ? refreshed.rows : models.value
      } catch {
        // 同步失败不阻塞页面，右侧检查器会提示失败原因。
      }
    }
    if (
      selectedModelId.value &&
      !usableModels.value.some((model) => model.modelId === selectedModelId.value)
    ) {
      selectedModelId.value = usableModels.value[0]?.modelId ?? null
    } else if (!selectedModelId.value && usableModels.value.length) {
      selectedModelId.value = usableModels.value[0].modelId
    }
  }

  const workspaceSessionParams = (session = currentSession.value) => {
    if (!session?.sessionId) {
      return null
    }
    const agentId = session.agentId || agent.id
    if (!agentId) {
      return null
    }
    return { agentId, sessionId: session.sessionId }
  }

  const resetWorkspaceState = () => {
    workspaceMcps.value = []
    workspaceSkills.value = []
    workspaceDir.value = { path: '', entries: [] }
  }

  const refreshWorkspaceMcps = async () => {
    const params = workspaceSessionParams()
    if (!params) {
      workspaceMcps.value = []
      return []
    }
    workspaceMcpsLoading.value = true
    try {
      const response = await listWorkspaceMcps(params)
      const rows = Array.isArray(response.rows) ? response.rows : []
      workspaceMcps.value = rows
      return rows
    } finally {
      workspaceMcpsLoading.value = false
    }
  }

  const refreshWorkspaceSkills = async () => {
    const params = workspaceSessionParams()
    if (!params) {
      workspaceSkills.value = []
      return []
    }
    workspaceSkillsLoading.value = true
    try {
      const response = await listWorkspaceSkills(params)
      const rows = Array.isArray(response.rows) ? response.rows : []
      workspaceSkills.value = rows
      return rows
    } finally {
      workspaceSkillsLoading.value = false
    }
  }

  const refreshMcpLibrary = async () => {
    mcpLibraryLoading.value = true
    try {
      const response = await listMcpLibrary()
      const rows = Array.isArray(response.rows) ? response.rows : []
      mcpLibrary.value = rows
      return rows
    } finally {
      mcpLibraryLoading.value = false
    }
  }

  const refreshSkillLibrary = async () => {
    skillLibraryLoading.value = true
    try {
      const response = await listSkillLibrary()
      const rows = Array.isArray(response.rows) ? response.rows : []
      skillLibrary.value = rows
      return rows
    } finally {
      skillLibraryLoading.value = false
    }
  }

  const browseWorkspaceDir = async (path = '') => {
    const params = workspaceSessionParams()
    if (!params) {
      workspaceDir.value = { path: '', entries: [] }
      return workspaceDir.value
    }
    workspaceDirLoading.value = true
    try {
      const response = await listWorkspaceDirectories({ ...params, path })
      const data = response.data || { path, entries: [] }
      workspaceDir.value = {
        path: data.path || '',
        entries: Array.isArray(data.entries) ? data.entries : [],
      }
      return workspaceDir.value
    } finally {
      workspaceDirLoading.value = false
    }
  }

  const previewWorkspaceFile = async (path) => {
    const params = workspaceSessionParams()
    if (!params) {
      return null
    }
    const response = await readWorkspaceText({ ...params, path })
    return response.data || null
  }

  const refreshWorkspaceState = async () => {
    if (!workspaceSessionParams()) {
      resetWorkspaceState()
      return
    }
    await Promise.allSettled([
      refreshWorkspaceMcps(),
      refreshWorkspaceSkills(),
      browseWorkspaceDir(workspaceDir.value.path || ''),
    ])
  }

  const ensureStream = async (session, after) => {
    const sessionId = session?.sessionId
    const agentId = session?.agentId || agent.id
    if (!sessionId || !agentId) {
      throw new Error('Missing session identity')
    }
    if (stream.isOpenFor(sessionId, agentId)) {
      return
    }
    await stream.start({ sessionId, agentId, after })
  }

  const handleStreamOpen = () => {
    streamConnected.value = true
    reconnecting.value = false
    if (expectReply && phase.value === 'connecting') {
      phase.value = 'streaming'
    }
  }

  const handleStreamError = (streamError, meta) => {
    if (!serviceOnline.value && meta?.fatal) {
      return
    }
    if (meta?.fatal) {
      reconnecting.value = false
      streamConnected.value = false
      if (!error.value) {
        error.value = streamError?.message || t('plugin.ai:agentChat.streamFailed')
      }
      return
    }
    reconnecting.value = true
  }

  const handleEvent = (event) => {
    if (!event || typeof event !== 'object') {
      return
    }
    if (event.id) {
      if (seenEventIds.has(event.id)) {
        return
      }
      seenEventIds.add(event.id)
    }
    const result = applyAgentEvent(chat, event)
    if (result.kind === 'ignored') {
      return
    }
    scrollTick.value += 1

    if (result.kind === 'reply-start') {
      expectReply = true
      phase.value = 'streaming'
      if (currentSession.value) {
        touchSession(currentSession.value.sessionId, {
          isRunning: true,
          updatedAt: new Date().toISOString(),
        })
      }
    } else if (result.kind === 'confirm') {
      phase.value = 'awaiting_confirm'
    } else if (result.kind === 'reply-end') {
      expectReply = false
      stopping.value = false
      phase.value = 'idle'
      if (stopTimeout) {
        clearTimeout(stopTimeout)
        stopTimeout = null
      }
      if (currentSession.value) {
        touchSession(currentSession.value.sessionId, {
          isRunning: false,
          updatedAt: new Date().toISOString(),
        })
      }
      scheduleSessionRefresh()
    } else if (result.kind === 'error') {
      if (event.type === 'REPLY_END') {
        expectReply = false
        stopping.value = false
        phase.value = 'idle'
        scheduleSessionRefresh()
      } else {
        error.value = chat.streamError || t('plugin.ai:agentChat.streamFailed')
      }
    }
  }

  const stream = useAgentStream({
    onEvent: handleEvent,
    onOpen: handleStreamOpen,
    onError: handleStreamError,
    onClose: () => {
      streamConnected.value = false
    },
  })

  const selectModel = (modelId) => {
    selectedModelId.value = modelId
    try {
      localStorage.setItem(SELECTED_MODEL_KEY, String(modelId))
    } catch {
      // 隐私模式下 localStorage 不可用时忽略。
    }
  }

  const switchSessionModel = async (modelId) => {
    selectModel(modelId)
    const session = currentSession.value
    if (!session) {
      return true
    }
    const target = usableModels.value.find((model) => model.modelId === modelId)
    try {
      const response = await updateAgentSession(
        session.sessionId,
        { modelId },
        { agentId: session.agentId || agent.id }
      )
      const data = response.data || {}
      touchSession(session.sessionId, {
        modelId: data.modelId ?? modelId,
        modelCode: data.modelCode || target?.modelCode || session.modelCode,
        modelClass: data.modelClass ?? '',
      })
      ElMessage.success(t('plugin.ai:agentChat.modelSwitched'))
      return true
    } catch (switchError) {
      error.value = switchError?.message || t('plugin.ai:agentChat.modelSwitchFailed')
      return false
    }
  }

  const switchPermissionMode = async (mode) => {
    const session = currentSession.value
    if (!session || !['default', 'explore'].includes(mode)) {
      return false
    }
    try {
      const response = await updateAgentSession(
        session.sessionId,
        { permissionMode: mode },
        { agentId: session.agentId || agent.id }
      )
      const data = response.data || {}
      touchSession(session.sessionId, {
        permissionMode: data.permissionMode || mode,
      })
      ElMessage.success(t('plugin.ai:agentChat.permissionUpdated'))
      return true
    } catch (permError) {
      error.value = permError?.message || t('plugin.ai:agentChat.permissionUpdateFailed')
      return false
    }
  }

  const saveAgentProfile = async (payload) => {
    if (!agent.id) {
      return false
    }
    const response = await updateAgentProfile(agent.id, payload)
    const data = response.data || {}
    Object.assign(agent, {
      id: data.agentId || agent.id,
      name: data.name ?? payload.name ?? agent.name,
      systemPrompt: data.systemPrompt ?? payload.systemPrompt ?? agent.systemPrompt,
      maxIters: data.maxIters ?? payload.maxIters ?? agent.maxIters,
    })
    ElMessage.success(t('plugin.ai:agentChat.agentSaved'))
    return true
  }

  const addMcpsToWorkspace = async (mcps) => {
    const params = workspaceSessionParams()
    if (!params) {
      throw new Error(t('plugin.ai:agentChat.sessionRequiredForWorkspace'))
    }
    const response = await addWorkspaceMcps({ mcps }, params)
    await Promise.allSettled([refreshWorkspaceMcps(), refreshMcpLibrary()])
    return response.data || {}
  }

  const attachMcpsFromLibrary = async (mcpIds) => {
    const params = workspaceSessionParams()
    if (!params) {
      throw new Error(t('plugin.ai:agentChat.sessionRequiredForWorkspace'))
    }
    const response = await addWorkspaceMcpsFromLibrary({ mcpIds }, params)
    await refreshWorkspaceMcps()
    return response.data || {}
  }

  const detachWorkspaceMcp = async (mcpName) => {
    const params = workspaceSessionParams()
    if (!params) {
      return
    }
    await removeWorkspaceMcp(mcpName, params)
    await refreshWorkspaceMcps()
  }

  const updateLibraryMcp = async (mcpId, body) => {
    const response = await updateMcpLibrary(mcpId, body)
    await refreshMcpLibrary()
    return response.data || {}
  }

  const deleteLibraryMcp = async (mcpId) => {
    await removeMcpLibrary(mcpId)
    await refreshMcpLibrary()
  }

  const uploadSkillFolder = async (files, onProgress) => {
    const params = workspaceSessionParams()
    if (!params) {
      throw new Error(t('plugin.ai:agentChat.sessionRequiredForWorkspace'))
    }
    await uploadWorkspaceSkill(files, params, onProgress)
    await refreshWorkspaceSkills()
  }

  const attachSkillsFromLibrary = async (skillIds) => {
    const params = workspaceSessionParams()
    if (!params) {
      throw new Error(t('plugin.ai:agentChat.sessionRequiredForWorkspace'))
    }
    const response = await addWorkspaceSkillsFromLibrary({ skillIds }, params)
    await refreshWorkspaceSkills()
    return response.data || {}
  }

  const detachWorkspaceSkill = async (skillName) => {
    const params = workspaceSessionParams()
    if (!params) {
      return
    }
    await removeWorkspaceSkill(skillName, params)
    await refreshWorkspaceSkills()
  }

  const deleteLibrarySkill = async (skillId) => {
    await removeSkillLibrary(skillId)
    await refreshSkillLibrary()
  }

  const resetChatState = () => {
    chat.messages = []
    chat.activeReplyId = null
    chat.pendingConfirm = null
    chat.streamError = null
    chat.lastFinishedReason = null
    seenEventIds.clear()
    expectReply = false
    phase.value = 'idle'
    historyLoading.value = false
    stopping.value = false
    error.value = ''
    reconnecting.value = false
    streamConnected.value = false
  }

  const newChat = () => {
    openToken += 1
    stream.abort()
    currentSession.value = null
    resetChatState()
    resetWorkspaceState()
    draft.value = ''
  }

  const openSession = async (session, options = {}) => {
    if (!session?.sessionId) {
      return
    }
    if (
      !options.force &&
      currentSession.value?.sessionId === session.sessionId &&
      chat.messages.length > 0
    ) {
      return
    }
    const token = ++openToken
    stream.abort()
    resetChatState()
    currentSession.value = { ...session }
    historyLoading.value = true
    phase.value = 'connecting'

    const agentId = session.agentId || agent.id
    try {
      const response = await getAgentMessages(session.sessionId, { agentId })
      if (token !== openToken) {
        return
      }
      const data = response.data || {}
      chat.messages = mapHistoryMessages(data.messages)
      chat.activeReplyId = null
      chat.pendingConfirm = null
      chat.streamError = null
      historyLoading.value = false
      phase.value = data.isRunning ? 'streaming' : 'idle'
      expectReply = Boolean(data.isRunning)
      if (data.isRunning) {
        touchSession(session.sessionId, { isRunning: true })
      }
      refreshWorkspaceState()
      ensureStream({ ...session, agentId }, data.eventCursor || undefined).catch((streamError) => {
        if (token === openToken) {
          error.value = streamError?.message || t('plugin.ai:agentChat.streamFailed')
        }
      })
    } catch (loadError) {
      if (token !== openToken) {
        return
      }
      historyLoading.value = false
      phase.value = 'idle'
      error.value = loadError?.message || t('plugin.ai:agentChat.historyFailed')
    }
  }

  const createSessionFor = async (text, token = openToken) => {
    if (!selectedModel.value) {
      error.value = t('plugin.ai:agentChat.noModelsTitle')
      return null
    }
    const response = await createAgentSession({
      modelId: selectedModel.value.modelId,
      name: makeSessionTitle(text) || undefined,
    })
    const data = response.data || {}
    const session = {
      sessionId: data.sessionId,
      agentId: data.agentId || agent.id,
      title: data.title || makeSessionTitle(text),
      modelId: data.modelId ?? selectedModel.value.modelId,
      modelCode: data.modelCode || selectedModel.value.modelCode,
      modelClass: data.modelClass ?? '',
      permissionMode: data.permissionMode || 'default',
      isRunning: true,
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    }
    sessions.value = [
      session,
      ...sessions.value.filter((item) => item.sessionId !== session.sessionId),
    ]
    if (token === openToken) {
      currentSession.value = session
      refreshWorkspaceState()
    }
    return session
  }

  const send = async (text) => {
    const rawText = String(text ?? '')
    const content = rawText.trim()
    if (!content || !serviceOnline.value || awaitingConfirm.value || sending.value) {
      return false
    }
    let session = currentSession.value
    if (!session && !selectedModel.value) {
      error.value = t('plugin.ai:agentChat.noModelsTitle')
      return false
    }

    const token = openToken
    const shouldClearDraft = draft.value === rawText
    sending.value = true
    error.value = ''
    chat.streamError = null

    if (shouldClearDraft) {
      // 立即清空输入框，避免等待建会话、SSE 建连与入队期间文本滞留。
      draft.value = ''
    }

    const userMessage = createUserMessage(content, { id: uuidv4() })
    chat.messages.push(userMessage)
    expectReply = true
    phase.value = 'streaming'
    scrollTick.value += 1
    if (session) {
      touchSession(session.sessionId, { isRunning: true, updatedAt: new Date().toISOString() })
    }

    const rollback = (message) => {
      if (token !== openToken) {
        return
      }
      const index = chat.messages.findIndex((item) => item.id === userMessage.id)
      if (index !== -1) {
        // 发送失败时回收乐观消息并按需恢复草稿，避免重试后出现重复。
        chat.messages.splice(index, 1)
      }
      const hasActiveAssistant = chat.messages.some(
        (item) => item.role === 'assistant' && item.streaming
      )
      if (!hasActiveAssistant) {
        if (session) {
          touchSession(session.sessionId, { isRunning: false })
        }
        phase.value = 'idle'
        expectReply = false
      }
      if (shouldClearDraft && !draft.value) {
        draft.value = rawText
      }
      error.value = message
    }

    try {
      if (!session) {
        try {
          session = await createSessionFor(content, token)
        } catch (createError) {
          rollback(createError?.message || t('plugin.ai:agentChat.sessionCreateFailed'))
          return false
        }
        if (!session) {
          rollback(t('plugin.ai:agentChat.noModelsTitle'))
          return false
        }
        if (token !== openToken) {
          return false
        }
      }

      // 先给 SSE 一个很短的建立窗口；若连接已打开则无需等待。
      // AgentScope 会持久化并重放事件，因此即使订阅稍晚也不会丢消息。
      const streamAgentId = session.agentId || agent.id
      if (!stream.isOpenFor(session.sessionId, streamAgentId)) {
        let connectTimer = null
        const connectWindow = new Promise((resolve) => {
          connectTimer = setTimeout(resolve, 300)
        })
        try {
          await Promise.race([ensureStream(session).catch(() => {}), connectWindow])
        } finally {
          clearTimeout(connectTimer)
        }
      }
      if (token !== openToken || currentSession.value?.sessionId !== session.sessionId) {
        return false
      }
      await sendAgentChat({
        agentId: streamAgentId,
        sessionId: session.sessionId,
        message: content,
        messageId: userMessage.id,
        modelId: currentSessionModelId.value ?? undefined,
      })
      if (currentModel.value) {
        touchSession(session.sessionId, {
          modelId: currentModel.value.modelId,
          modelCode: currentModel.value.modelCode,
        })
      }
      if (!stream.isActiveFor(session.sessionId, streamAgentId)) {
        ensureStream(session).catch(() => {})
      }
      return true
    } catch (sendError) {
      rollback(sendError?.message || t('plugin.ai:agentChat.sendFailed'))
      return false
    } finally {
      sending.value = false
    }
  }

  const stop = async () => {
    const session = currentSession.value
    if (!session || stopping.value) {
      return
    }
    stopping.value = true
    try {
      await interruptAgentSession(session.sessionId, {
        agentId: session.agentId || agent.id,
        replyId: chat.activeReplyId || undefined,
      })
      if (stopTimeout) {
        clearTimeout(stopTimeout)
      }
      stopTimeout = setTimeout(() => {
        stopping.value = false
        stopTimeout = null
        if (phase.value === 'streaming') {
          phase.value = 'idle'
          expectReply = false
        }
      }, 10_000)
    } catch (interruptError) {
      stopping.value = false
      error.value = interruptError?.message || t('plugin.ai:agentChat.stopFailed')
    }
  }

  const confirmTools = async (decisions) => {
    const pending = chat.pendingConfirm
    const session = currentSession.value
    if (!pending || !session) {
      return false
    }
    const results = decisions.map((decision) => ({
      confirmed: Boolean(decision.confirmed),
      tool_call: decision.toolCall,
    }))
    try {
      await confirmAgentTools({
        agentId: session.agentId || agent.id,
        sessionId: session.sessionId,
        replyId: pending.replyId,
        confirmResults: results,
      })
      resolvePendingConfirm(chat)
      phase.value = 'streaming'
      expectReply = true
      scrollTick.value += 1
      return true
    } catch (confirmError) {
      error.value = confirmError?.message || t('plugin.ai:agentChat.confirmFailed')
      return false
    }
  }

  const renameSession = async (session, name) => {
    const title = String(name || '').trim()
    if (!session || !title) {
      return false
    }
    try {
      await updateAgentSession(
        session.sessionId,
        { name: title },
        { agentId: session.agentId || agent.id }
      )
      touchSession(session.sessionId, { title })
      ElMessage.success(t('plugin.ai:agentChat.renamed'))
      return true
    } catch (renameError) {
      error.value = renameError?.message || t('plugin.ai:agentChat.renameFailed')
      return false
    }
  }

  const deleteSession = async (session) => {
    if (!session) {
      return false
    }
    try {
      await ElMessageBox.confirm(
        t('plugin.ai:agentChat.deleteConfirm', { name: displayTitle(session) }),
        t('plugin.ai:agentChat.deleteTitle'),
        {
          confirmButtonText: t('plugin.ai:agentChat.delete'),
          cancelButtonText: t('plugin.ai:agentChat.cancel'),
          type: 'warning',
        }
      )
    } catch {
      return false
    }
    try {
      await deleteAgentSession(session.sessionId, { agentId: session.agentId || agent.id })
      sessions.value = sessions.value.filter((item) => item.sessionId !== session.sessionId)
      if (currentSession.value?.sessionId === session.sessionId) {
        newChat()
      }
      ElMessage.success(t('plugin.ai:agentChat.deleted'))
      return true
    } catch (deleteError) {
      error.value = deleteError?.message || t('plugin.ai:agentChat.deleteFailed')
      return false
    }
  }

  const syncModels = async () => {
    try {
      const response = await syncAgentModels({})
      const failed = (response.data?.results || []).filter((item) => !item.success)
      await refreshModels()
      if (failed.length) {
        ElMessage.warning(t('plugin.ai:agentChat.syncPartial', { count: failed.length }))
      } else {
        ElMessage.success(t('plugin.ai:agentChat.syncDone'))
      }
      return true
    } catch (syncError) {
      error.value = syncError?.message || t('plugin.ai:agentChat.syncFailed')
      return false
    }
  }

  const retryConnection = async () => {
    if (serviceOnline.value && currentSession.value) {
      await openSession(currentSession.value, { force: true })
      return
    }
    await bootstrap({ autoOpen: false })
  }

  const bootstrap = async (options = {}) => {
    booting.value = true
    bootError.value = ''
    error.value = ''
    openToken += 1
    stream.abort()
    currentSession.value = null
    resetChatState()
    resetWorkspaceState()

    try {
      const health = await getAgentHealth()
      serviceOnline.value = health?.data?.status === 'ok'
    } catch {
      serviceOnline.value = false
    }

    if (!serviceOnline.value) {
      bootError.value = 'service'
      booting.value = false
      phase.value = 'error'
      return
    }

    try {
      const agentResponse = await listAgents()
      const firstAgent = agentResponse?.data?.agents?.[0]
      if (firstAgent) {
        Object.assign(agent, {
          id: firstAgent.agentId || '',
          name: firstAgent.name || t('plugin.ai:agentChat.defaultAgentName'),
          systemPrompt: firstAgent.systemPrompt || '',
          maxIters: firstAgent.maxIters || 50,
        })
      }

      const [modelResponse, sessionResponse] = await Promise.all([
        listAgentModels(),
        listAgentSessions(),
      ])
      models.value = Array.isArray(modelResponse.rows) ? modelResponse.rows : []
      sessions.value = Array.isArray(sessionResponse.rows) ? sessionResponse.rows : []

      const pendingSync = models.value.filter(
        (model) => model.status === '0' && model.syncStatus === '1'
      )
      if (pendingSync.length && checkPermi(['ai:agent:sync'])) {
        try {
          await syncAgentModels({ modelIds: pendingSync.map((model) => model.modelId) })
          const refreshed = await listAgentModels()
          models.value = Array.isArray(refreshed.rows) ? refreshed.rows : models.value
        } catch {
          // 同步失败不阻塞页面：模型列表会显示同步状态与失败原因。
        }
      }

      let stored = null
      try {
        stored = Number(localStorage.getItem(SELECTED_MODEL_KEY)) || null
      } catch {
        stored = null
      }
      const available = usableModels.value
      const storedModel = available.find((model) => model.modelId === stored)
      if (storedModel) {
        selectedModelId.value = storedModel.modelId
      } else if (available.length) {
        selectedModelId.value = available[0].modelId
      } else {
        selectedModelId.value = null
      }

      booting.value = false
      phase.value = 'idle'
      if (options.autoOpen !== false && sessions.value.length) {
        await openSession(sessions.value[0])
      }
    } catch (loadError) {
      booting.value = false
      phase.value = 'error'
      bootError.value = 'load'
      error.value = loadError?.message || t('plugin.ai:agentChat.loadFailed')
    }
  }

  /**
   * 路由从模型管理切回时，刷新模型与健康状态而不打断当前对话。
   */
  const activate = async () => {
    if (booting.value) {
      return
    }
    try {
      const health = await getAgentHealth()
      const wasOnline = serviceOnline.value
      serviceOnline.value = health?.data?.status === 'ok'
      if (!wasOnline && serviceOnline.value) {
        await bootstrap()
        return
      }
      if (!serviceOnline.value) {
        return
      }
      await Promise.allSettled([refreshModels(), refreshSessions()])
    } catch {
      // 激活刷新保持静默。
    }
  }

  const dispose = () => {
    openToken += 1
    stream.abort()
    if (sessionRefreshTimer) {
      clearTimeout(sessionRefreshTimer)
      sessionRefreshTimer = null
    }
    if (stopTimeout) {
      clearTimeout(stopTimeout)
      stopTimeout = null
    }
  }

  return {
    agent,
    models,
    usableModels,
    modelSyncIssues,
    sessions,
    currentSession,
    currentSessionModelId,
    activePermissionMode,
    selectedModelId,
    selectedModel,
    currentModel,
    currentModelCode,
    lastAssistant,
    pendingConfirm,
    messages: computed(() => chat.messages),
    chat,
    booting,
    historyLoading,
    serviceOnline,
    bootError,
    phase,
    status,
    streaming,
    sending,
    awaitingConfirm,
    canChat,
    stopping,
    reconnecting,
    streamConnected,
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
    selectModel,
    switchSessionModel,
    switchPermissionMode,
    saveAgentProfile,
    refreshSessions,
    refreshModels,
    syncModels,
    refreshWorkspaceMcps,
    refreshWorkspaceSkills,
    refreshMcpLibrary,
    refreshSkillLibrary,
    browseWorkspaceDir,
    previewWorkspaceFile,
    refreshWorkspaceState,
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
  }
}
