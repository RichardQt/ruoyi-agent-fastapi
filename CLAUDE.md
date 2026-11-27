# 项目 Agent 规则

## 代码检索（CodeGraph）

- 本项目已建立 CodeGraph 索引（仓库根目录 `.codegraph/`）。
- 检索代码、定位符号、理解调用链时，优先使用 CodeGraph：
  - MCP 工具可用时：`codegraph_explore`（一次返回相关符号源码与调用路径）。
  - 命令行：`codegraph explore "<问题或符号>"`，或 `codegraph query` / `codegraph node`。
- 再用 Grep/Read 精读目标文件；CodeGraph 不可用或索引缺失时，回退常规检索。
- 代码变更后运行 `codegraph sync` 增量更新；索引异常时用 `codegraph status` 检查，必要时 `codegraph init` 重建。

## AgentScope 集成

- `agentscope/` 是与上游同步的第三方克隆，禁止直接修改；自定义服务代码放在 `ai-service/`。
- RuoYi 后端通过 `plugins/ai` 的 BFF 访问 AgentScope 独立服务，不在后端 venv 中安装 AgentScope。
