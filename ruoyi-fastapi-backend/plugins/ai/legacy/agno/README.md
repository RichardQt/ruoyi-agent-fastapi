# Agno 旧对话归档

此目录保留原 `plugins/ai` 的 Agno 对话实现，仅作参考，**不参与**插件路由扫描、实体注册和依赖检查。

- 前端旧「AI 对话」入口已从 `plugin.yaml` 移除。
- 表 `ai_chat_config` 由 `001_init.sql` 保留，历史数据不迁移。
- 新对话运行时为 AgentScope 独立服务（`ai-service/`），经 RuoYi BFF 访问。
- 不要在此目录添加新功能；需要恢复旧对话时，请单独评估依赖与安全。
