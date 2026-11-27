# RuoYi AgentScope Sidecar

AgentScope 2.x 的独立 FastAPI 服务，供 RuoYi-FastAPI 的 `plugins/ai` BFF 调用。RuoYi 后端不安装 AgentScope。

## 架构

- 浏览器 → RuoYi BFF（:9099，JWT/权限/SSE 代理）→ 本服务（:9100）
- 本服务使用独立 MySQL 库 `ruoyi_agentscope`（AgentScope 原生表名 `agents`/`sessions`/`messages` 等，禁止与主库同库）。
- 会话、消息、知识库元数据、SOP 运行记录由 AgentScope 持久化；RuoYi 侧只保存模型绑定与用户代理映射。
- 向量库默认 Qdrant 本地 path；多用户/生产建议独立 Qdrant 服务。

## 前置条件

- Python 3.11（与 `ruoyi-fastapi-backend/.venv` 一致）
- MySQL 8（独立库/账号）
- 本地 `agentscope/` 克隆（与上游同步，不要修改）

## 初始化

```powershell
cd D:\mynj\RuoYi-FastAPI
# 1. 以 MySQL 管理员创建独立库/账号（见 sql/create_database.sql）
# 2. 安装侧车依赖
.\ai-service\scripts\setup.ps1
# 3. 编辑 ai-service/.env，填入 AI_SERVICE_INTERNAL_TOKEN 与数据库密码
# 4. 启动
.\ai-service\scripts\run-dev.ps1
```

`start-services.ps1` 会自动生成 `.run/ai-service.token` 并注入 `AI_SERVICE_INTERNAL_TOKEN`，后端与侧车共用同一个值。

## 配置

所有配置使用 `AI_SERVICE_` 前缀，见 `.env.example`。关键项：

- `AI_SERVICE_INTERNAL_TOKEN`：必填；侧车除 `/healthz` 外都校验 `X-Internal-Token`。
- `AI_SERVICE_STORAGE_URL`：独立 MySQL，如 `mysql+asyncmy://ruoyi_ai:<password>@127.0.0.1:3306/ruoyi_agentscope`。
- `AI_SERVICE_QDRANT_MODE`：`path`（本地目录）或 `url`（Qdrant 服务）。
- `AI_SERVICE_ALLOWED_STDIO_COMMANDS=[]`：默认禁止 stdio MCP。
- `AI_SERVICE_ENABLE_SCHEDULER=false`：Phase 1 不启用定时任务。

## 安全

- 仅监听 `127.0.0.1`；浏览器不能直连。
- `X-Internal-Token` 必须匹配；`X-User-ID` 仅由 RuoYi BFF 注入。
- 工具只读白名单：`Read`/`Glob`/`Grep`/任务工具/`get_current_time`；`Bash`/`PowerShell`/`Write`/`Edit` 等一律拒绝。
- 生产开放更多工具前，先切换到 Docker/sandbox workspace。

## 接口

AgentScope 原生接口（由 BFF 代理）：

- `POST /chat/`、`GET /sessions/{id}/stream`、`GET /sessions/{id}/messages`
- `POST /sessions/`、`PATCH/DELETE /sessions/{id}`、`POST /sessions/{id}/interrupt`
- `GET/POST /agent/`、`GET /agent/schema/v2`
- `GET/POST /credential/`、`GET /model/`
- Phase 2：`/knowledge_base/*`；Phase 3：`/sop/*`
- `GET /healthz`（无需 token，仅本机）

## 测试

```powershell
cd ai-service
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest tests -q
```

## 版本

- AgentScope 克隆：`7167d2a2`（main == 上游 main）。
- 升级时先 `git -C agentscope fetch upstream && git merge upstream/main`，再重装本服务依赖并跑测试。
