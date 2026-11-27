import request from '@/utils/request'

/**
 * AgentScope 智能体对话及工作台接口。
 *
 * 普通 JSON 请求统一走 axios，以复用鉴权、国际化和传输加密；
 * SSE 流由 useAgentStream 通过 fetch 直接建立，避免响应被解密或缓冲；
 * Skill 文件夹 multipart 上传关闭传输层加密与防重提交序列化。
 */

// 获取 AgentScope 服务健康状态
export function getAgentHealth() {
  return request({
    url: '/ai/agent/health',
    method: 'get',
  })
}

// 获取当前用户的智能体（首次访问会按需创建）
export function listAgents() {
  return request({
    url: '/ai/agent/list',
    method: 'get',
  })
}

// 更新当前用户的智能体配置（名称、系统提示词、max_iters）
export function updateAgentProfile(agentId, data) {
  return request({
    url: '/ai/agent/profile/' + encodeURIComponent(agentId),
    method: 'patch',
    data,
  })
}

// 获取可用于智能体对话的模型及同步状态
export function listAgentModels() {
  return request({
    url: '/ai/agent/model/list',
    method: 'get',
  })
}

// 创建会话
export function createAgentSession(data) {
  return request({
    url: '/ai/agent/session',
    method: 'post',
    data,
  })
}

// 获取会话列表
export function listAgentSessions(params) {
  return request({
    url: '/ai/agent/session/list',
    method: 'get',
    params,
  })
}

// 获取会话历史消息
export function getAgentMessages(sessionId, params) {
  return request({
    url: '/ai/agent/session/' + encodeURIComponent(sessionId) + '/messages',
    method: 'get',
    params,
  })
}

// 发送消息（入队，事件通过 SSE 推送）
export function sendAgentChat(data) {
  return request({
    url: '/ai/agent/chat',
    method: 'post',
    data,
  })
}

// 提交工具调用人工确认
export function confirmAgentTools(data) {
  return request({
    url: '/ai/agent/chat/confirm',
    method: 'post',
    data,
  })
}

// 中断正在生成或等待确认的回复
export function interruptAgentSession(sessionId, params) {
  return request({
    url: '/ai/agent/session/' + encodeURIComponent(sessionId) + '/interrupt',
    method: 'post',
    params,
  })
}

// 更新会话（重命名 / 切换模型 / 切换权限模式）
export function updateAgentSession(sessionId, data, params) {
  return request({
    url: '/ai/agent/session/' + encodeURIComponent(sessionId),
    method: 'patch',
    data,
    params,
  })
}

// 重命名会话（兼容别名）
export function renameAgentSession(sessionId, data, params) {
  return updateAgentSession(sessionId, data, params)
}

// 删除会话
export function deleteAgentSession(sessionId, params) {
  return request({
    url: '/ai/agent/session/' + encodeURIComponent(sessionId),
    method: 'delete',
    params,
  })
}

// 测试模型连通性（同步凭证并发送一次性探测）
export function testAgentModel(modelId) {
  return request({
    url: '/ai/agent/model/test/' + modelId,
    method: 'post',
    timeout: 60000,
  })
}

// 同步模型到 AgentScope
export function syncAgentModels(data) {
  return request({
    url: '/ai/agent/model/sync',
    method: 'post',
    data,
  })
}

// 获取模型同步状态
export function getAgentModelSyncStatus() {
  return request({
    url: '/ai/agent/model/sync/status',
    method: 'get',
  })
}

// ----------------------------------------------------------------------
// Workspace MCP / Skill / Files
// ----------------------------------------------------------------------

export function listWorkspaceMcps(params) {
  return request({
    url: '/ai/agent/workspace/mcp',
    method: 'get',
    params,
  })
}

export function addWorkspaceMcps(data, params) {
  return request({
    url: '/ai/agent/workspace/mcp',
    method: 'post',
    data,
    params,
    timeout: 45000,
  })
}

export function addWorkspaceMcpsFromLibrary(data, params) {
  return request({
    url: '/ai/agent/workspace/mcp/from-library',
    method: 'post',
    data,
    params,
    timeout: 45000,
  })
}

export function removeWorkspaceMcp(mcpName, params) {
  return request({
    url: '/ai/agent/workspace/mcp/' + encodeURIComponent(mcpName),
    method: 'delete',
    params,
  })
}

export function listWorkspaceSkills(params) {
  return request({
    url: '/ai/agent/workspace/skill',
    method: 'get',
    params,
  })
}

export function uploadWorkspaceSkill(files, params, onProgress) {
  const formData = new FormData()
  const entries = files.map((file) => ({
    path: file.webkitRelativePath || file.name,
    size: file.size,
  }))
  formData.append('manifest', JSON.stringify({ entries }))
  for (const file of files) {
    formData.append('files', file)
  }
  return request({
    url: '/ai/agent/workspace/skill/upload',
    method: 'post',
    params,
    data: formData,
    timeout: 60000,
    headers: {
      'Content-Type': 'multipart/form-data',
      encrypt: false,
      repeatSubmit: false,
    },
    onUploadProgress: (event) => {
      if (onProgress && event.total) {
        onProgress(Math.round((event.loaded * 100) / event.total))
      }
    },
  })
}

export function addWorkspaceSkillsFromLibrary(data, params) {
  return request({
    url: '/ai/agent/workspace/skill/from-library',
    method: 'post',
    data,
    params,
    timeout: 60000,
  })
}

export function removeWorkspaceSkill(skillName, params) {
  return request({
    url: '/ai/agent/workspace/skill/' + encodeURIComponent(skillName),
    method: 'delete',
    params,
  })
}

export function listWorkspaceDirectories(params) {
  return request({
    url: '/ai/agent/workspace/directories',
    method: 'get',
    params,
  })
}

export function readWorkspaceText(params) {
  return request({
    url: '/ai/agent/workspace/files/text',
    method: 'get',
    params,
  })
}

// ----------------------------------------------------------------------
// Personal MCP / Skill Libraries & Public Hubs
// ----------------------------------------------------------------------

export function listMcpLibrary() {
  return request({
    url: '/ai/agent/mcp/list',
    method: 'get',
  })
}

export function updateMcpLibrary(mcpId, data) {
  return request({
    url: '/ai/agent/mcp/' + encodeURIComponent(mcpId),
    method: 'patch',
    data,
  })
}

export function removeMcpLibrary(mcpId) {
  return request({
    url: '/ai/agent/mcp/' + encodeURIComponent(mcpId),
    method: 'delete',
  })
}

export function listMcpHubs() {
  return request({
    url: '/ai/agent/hub/mcp',
    method: 'get',
  })
}

export function listMcpHubCards(hubId, params) {
  return request({
    url: '/ai/agent/hub/mcp/' + encodeURIComponent(hubId) + '/cards',
    method: 'get',
    params,
    timeout: 30000,
  })
}

export function getMcpHubCard(hubId, params) {
  return request({
    url: '/ai/agent/hub/mcp/' + encodeURIComponent(hubId) + '/card',
    method: 'get',
    params,
    timeout: 30000,
  })
}

export function installMcpHubCard(hubId, data) {
  return request({
    url: '/ai/agent/hub/mcp/' + encodeURIComponent(hubId) + '/install',
    method: 'post',
    data,
    timeout: 30000,
  })
}

export function listSkillLibrary() {
  return request({
    url: '/ai/agent/skill/list',
    method: 'get',
  })
}

export function getSkillLibraryDetail(skillId) {
  return request({
    url: '/ai/agent/skill/' + encodeURIComponent(skillId),
    method: 'get',
  })
}

export function removeSkillLibrary(skillId) {
  return request({
    url: '/ai/agent/skill/' + encodeURIComponent(skillId),
    method: 'delete',
  })
}

export function listSkillHubs() {
  return request({
    url: '/ai/agent/hub/skill',
    method: 'get',
  })
}

export function listSkillHubCards(hubId, params) {
  return request({
    url: '/ai/agent/hub/skill/' + encodeURIComponent(hubId) + '/cards',
    method: 'get',
    params,
    timeout: 30000,
  })
}

export function getSkillHubCard(hubId, params) {
  return request({
    url: '/ai/agent/hub/skill/' + encodeURIComponent(hubId) + '/card',
    method: 'get',
    params,
    timeout: 30000,
  })
}

export function installSkillHubCard(hubId, data) {
  return request({
    url: '/ai/agent/hub/skill/' + encodeURIComponent(hubId) + '/install',
    method: 'post',
    data,
    timeout: 30000,
  })
}
