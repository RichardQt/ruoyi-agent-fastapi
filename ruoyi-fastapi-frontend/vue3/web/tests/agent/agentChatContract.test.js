import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const webRoot = resolve(import.meta.dirname, '..', '..')
const indexVue = readFileSync(resolve(webRoot, 'plugins/ai/views/agent-chat/index.vue'), 'utf8')
const agentJs = readFileSync(resolve(webRoot, 'plugins/ai/api/agent.js'), 'utf8')
const headerVue = readFileSync(
  resolve(webRoot, 'plugins/ai/views/agent-chat/components/ChatHeader.vue'),
  'utf8'
)
const useAgentChatJs = readFileSync(
  resolve(webRoot, 'plugins/ai/composables/agent/useAgentChat.js'),
  'utf8'
)
const themeCss = readFileSync(resolve(webRoot, 'plugins/ai/views/agent-chat/theme.css'), 'utf8')
const sessionRailVue = readFileSync(
  resolve(webRoot, 'plugins/ai/views/agent-chat/components/SessionRail.vue'),
  'utf8'
)
const inspectorVue = readFileSync(
  resolve(webRoot, 'plugins/ai/views/agent-chat/components/ChatInspector.vue'),
  'utf8'
)

assert.match(
  indexVue,
  /defineOptions\(\s*\{\s*name:\s*['"]AgentChat['"]\s*\}\s*\)/,
  'AgentChat component name must match plugin.yaml routeName so keep-alive preserves state'
)

assert.match(
  indexVue,
  /onActivated\([\s\S]*activate\(\)/,
  'onActivated must refresh models and sessions when returning from Model Management'
)

assert.match(
  useAgentChatJs,
  /sendAgentChat\(\{[\s\S]*modelId:/,
  'sendAgentChat must carry modelId so BFF reconciles session chat_model_config before sending'
)

assert.match(
  agentJs,
  /uploadWorkspaceSkill[\s\S]*'Content-Type':\s*'multipart\/form-data'[\s\S]*encrypt:\s*false[\s\S]*repeatSubmit:\s*false/,
  'uploadWorkspaceSkill must bypass transport encryption and repeat-submit serialization'
)

assert.doesNotMatch(
  headerVue,
  /v-if="hasSession"[\s\S]*model-chip[\s\S]*v-else[\s\S]*model-select/,
  'Model selector must remain switchable inside active sessions'
)

assert.match(
  themeCss,
  /\.agent-chat-theme\s+aside\s*\{[\s\S]*margin:\s*0;[\s\S]*padding:\s*0;/,
  'theme.css must reset RuoYi global aside padding/margin/line-height rules'
)

assert.match(
  sessionRailVue,
  /@click="\$emit\('collapse'\)"/,
  'SessionRail must expose a collapse button in its header'
)

assert.match(
  indexVue,
  /agent-chat-page__rail-shell[\s\S]*['"]?is-collapsed['"]?:\s*railCollapsed/,
  'Desktop session rail must collapse cleanly via railCollapsed state'
)

assert.match(
  indexVue,
  /agent-chat-page__inspector-shell[\s\S]*['"]?is-collapsed['"]?:\s*inspectorCollapsed/,
  'Desktop right workbench panel must collapse cleanly via inspectorCollapsed state'
)

assert.doesNotMatch(
  inspectorVue,
  /v-if="!pinned"/,
  'ChatInspector close/collapse control must remain available on desktop'
)

assert.doesNotMatch(
  indexVue,
  /await\s+send\([\s\S]{0,80}draft\.value\s*=\s*''/,
  'handleSend must not wait for send() network roundtrips before clearing draft'
)

assert.match(
  useAgentChatJs,
  /const\s+send\s*=\s*async[\s\S]*draft\.value\s*=\s*''[\s\S]*await\s+createSessionFor[\s\S]*await\s+sendAgentChat/,
  'send() must clear draft optimistically before awaiting session creation and chat enqueue'
)

assert.match(
  useAgentChatJs,
  /if\s*\(shouldClearDraft\s*&&\s*!draft\.value\)\s*\{\s*draft\.value\s*=\s*rawText\s*\}/,
  'send() rollback must restore draft on failure without clobbering newly typed text'
)
