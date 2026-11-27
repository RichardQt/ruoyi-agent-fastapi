# AI 管理插件（AgentScope 运行时）

AI 管理插件负责模型配置与智能体对话的 BFF 层。浏览器只访问 RuoYi 后端，后端通过 `plugins/ai` 调用本机 AgentScope 侧车（`ai-service/`），不把 AgentScope 安装进后端虚拟环境。

```text
Vue3 plugins/ai/views/agent-chat
        │  JWT + fetch SSE
        ▼
RuoYi BFF  plugins/ai  :9099
        │  X-User-ID + X-Internal-Token
        ▼
AgentScope sidecar  ai-service  :9100
        ├─ AsyncSQLAlchemyStorage → MySQL ruoyi_agentscope
        ├─ Qdrant / 本地工作区
        └─ sessions / events / credentials / HITL
```

## 菜单与页面

| 菜单 | 组件 | 说明 |
|---|---|---|
| AI 管理 / 模型管理 | `plugin/ai/model/index` | 维护模型与 API Key，作为模型唯一真源 |
| 知识库 / 知识库管理 | `plugin/ai/knowledge/index` | 占位，Phase 2 |
| 知识库 / 知识库对话 | `plugin/ai/knowledge-chat/index` | 占位，Phase 2 |
| 知识库 / 知识图谱 | `plugin/ai/knowledge-graph/index` | 占位，Phase 4 |
| 智能体 / 智能体编排 | `plugin/ai/orchestration/index` | 占位，Phase 3 |
| 智能体 / 智能体应用 | `plugin/ai/apps/index` | 占位，Phase 3 |
| 智能体 / 智能体对话 | `plugin/ai/agent-chat/index` | AgentScope 对话工作台 |

Vue3 前端实现位于 `ruoyi-fastapi-frontend/vue3/web/plugins/ai`：

```text
plugins/ai/
  api/
    model.js
    agent.js
  composables/agent/
    useAgentChat.js
    useAgentStream.js
    useChatScroll.js
  utils/agent/
    sseParser.js
    chatEventReducer.js
    historyMapper.js
    format.js
  views/agent-chat/
    index.vue
    theme.css
    components/*.vue
```

Vue2/React 目前保留占位页面；智能体对话的完整交互在 Vue3 实现。

## 接口与权限

| 方法 | 路径 | 说明 | 权限 |
|---|---|---|---|
| GET | `/ai/agent/health` | 侧车健康检查 | `ai:agent:chat` |
| GET | `/ai/agent/list` | 当前用户智能体（按需供应） | `ai:agent:chat` |
| GET | `/ai/agent/model/list` | 可见模型与同步状态 | `ai:agent:chat` |
| POST | `/ai/agent/session` | 创建会话 | `ai:agent:chat` |
| GET | `/ai/agent/session/list` | 会话列表 | `ai:agent:chat` |
| GET | `/ai/agent/session/{id}/messages` | 历史消息与 SSE 游标 | `ai:agent:chat` |
| GET | `/ai/agent/session/{id}/stream` | SSE 事件代理 | `ai:agent:chat` |
| POST | `/ai/agent/chat` | 发送消息（入队） | `ai:agent:chat` |
| POST | `/ai/agent/chat/confirm` | HITL 工具确认 | `ai:agent:chat` |
| POST | `/ai/agent/session/{id}/interrupt` | 停止回复 | `ai:agent:chat` |
| PATCH/DELETE | `/ai/agent/session/{id}` | 重命名/删除 | `ai:agent:chat` |
| POST | `/ai/agent/model/sync` | 全量/指定模型同步 | `ai:agent:sync` |
| GET | `/ai/agent/model/sync/status` | 同步状态 | `ai:agent:sync` |

模型管理沿用 `/ai/model` 与 `ai:model:*` 权限。

## 模型同步

`ai_models` 是模型配置的唯一真源，`ai_agent_model_binding` 记录每个模型对应的 AgentScope 凭证。

- 首次创建会话或调用 `/ai/agent/model/sync` 时，BFF 解密 API Key、构建凭证并写入侧车；相同配置通过 HMAC 哈希跳过。
- 映射覆盖 OpenAI / OpenAIResponses、Anthropic、DashScope、DeepSeek、Google、Ollama、xAI、Moonshot、MiniMax、Volcengine、TypeSafe，以及有 Base URL 的 OpenAI 兼容供应商。
- embedding / rerank / tts / asr 模型不参与对话；Cohere、Meta 等未支持供应商会返回可读错误并记录同步状态。
- 删除模型后执行一次同步会清理不再存在的凭证。
- 模型校验失败不回滚模型本身；前端在回复详情中展示同步失败原因并提供同步入口。

## 配置

后端读取以下环境变量（不写入仓库）：

```text
AI_SERVICE_BASE_URL=http://127.0.0.1:9100
AI_SERVICE_INTERNAL_TOKEN=<与 ai-service 共享的内部令牌>
AI_SERVICE_PLATFORM_OWNER_ID=ruoyi:platform
AI_SERVICE_CONNECT_TIMEOUT=5
AI_SERVICE_REQUEST_TIMEOUT=30
```

侧车的完整配置位于 `ai-service/.env`（gitignored）。根目录 `start-services.ps1` 会生成 `.run/ai-service.token`，并在启动侧车与后端时注入同一令牌。

## 身份与安全

- 控制面（模型凭证同步）使用 `ruoyi:platform`；用户会话与聊天使用 `ruoyi:u{user_id}`。
- 浏览器请求的 `Authorization`、`X-User-ID` 不会透传给侧车。
- 侧车只监听 `127.0.0.1`，除 `/healthz` 外强制 `X-Internal-Token`，拒绝 WebSocket。
- `PlatformSharedResourcePolicy` 将平台凭证以只读方式共享给用户。
- `SafeToolMiddleware` 仅允许 Read/Glob/Grep/Task*/get_current_time，拒绝 Bash、PowerShell、Write、Edit 等写操作。
- 每用户独立 Agent 与 workspace，避免跨用户文件访问。
- 生产环境如需开放更多工具，应先切换到容器/Sandbox 工作区。

## 会话与 SSE

- 会话、消息、事件由侧车持久化；BFF 通过 `StreamingResponse` 原样转发 SSE，并设置 `Cache-Control: no-transform` 与 `X-Accel-Buffering: no`。
- 前端使用 `fetch` + `ReadableStream` 解析 SSE，不走 axios，避免响应解密或缓冲。
- 事件归约支持 `REPLY_START`、思考/文本块、工具调用与结果、`REQUIRE_USER_CONFIRM`、`MODEL_CALL_*`、`REPLY_END` 与 `CUSTOM`。
- 断线按退避策略重连；事件按 `id` 去重，切换会话或停止时取消上游流。
- 历史消息通过 `eventCursor` 续订，刷新页面后可恢复进行中的回复。

## 目录说明

```text
plugins/ai/
  plugin.yaml
  config.py
  controller/
    ai_model_controller.py
    ai_agent_controller.py
  service/
    ai_model_service.py
    ai_agent_client.py
    ai_agent_mapping.py
    ai_agent_sync_service.py
    ai_agent_service.py
  dao/
    ai_model_dao.py
    ai_agent_dao.py
  entity/
    do/
    vo/
  migrations/
    mysql/001_init.sql
    mysql/002_agent_platform.sql
    mysql/003_knowledge_route_name.sql
    postgresql/...
  seeds/
  legacy/agno/          # 旧 Agno 对话已归档，不参与扫描
  README.md
```

## 安装与启动

```powershell
# 1. 侧车环境（首次）
ai-service\scripts\setup.ps1
# 2. 检查并安装插件
cd ruoyi-fastapi-backend
.venv\Scripts\ruoyi.exe plugin check ai --env=dev
.venv\Scripts\ruoyi.exe plugin install ai --env=dev --yes
.venv\Scripts\ruoyi.exe plugin enable ai --env=dev --yes
# 3. 启动前端、后端与侧车
cd ..
powershell -File .\start-services.ps1
```

已有安装升级插件时使用 `plugin upgrade ai --env=dev --yes`。首次安装前需准备独立 MySQL 库 `ruoyi_agentscope`，见 `ai-service/sql/create_database.sql`。

## 数据库迁移

- `001_init.sql`：`ai_models`、`ai_chat_config` 与供应商字典。
- `002_agent_platform.sql`：`ai_agent_model_binding`、`ai_agent_profile`。
- `003_knowledge_route_name.sql`：修复知识库目录与首页子菜单的路由名冲突。

迁移在插件生命周期内执行，支持 MySQL 与 PostgreSQL。旧 Agno 聊天表保留不迁移。

## 测试

```powershell
# 后端插件与实体测试
cd ruoyi-fastapi-backend
.venv\Scripts\python.exe -m pytest tests/plugins/sample_plugins/test_ai_plugin.py tests/test_entity_time_columns.py -q

# 侧车安全/健康测试
cd ..\ai-service
.venv\Scripts\python.exe -m pytest tests -q

# 前端纯函数测试与构建
cd ..\ruoyi-fastapi-frontend\vue3\web
pnpm test:agent
pnpm build:prod
```

离线联调可使用 `ai-service/tests/fake_openai_server.py`，在模型管理中将 Base URL 指向 `http://127.0.0.1:9101/v1`，模型编码使用 `fake-chat`。

## 开发约定

- 不改 `agentscope/` 第三方克隆；业务装配只放在 `ai-service/src/ai_service`。
- 不在后端虚拟环境安装 AgentScope；BFF 只使用已有的 `httpx`。
- 控制器放在 `controller/`，新增权限时同步更新 `plugin.yaml`。
- 不要把 API Key、内部令牌或数据库口令写入代码、日志或前端。
- 前端菜单组件路径必须为 `plugin/ai/...`，文件放在 Web 工程的 `plugins/ai/views`。
