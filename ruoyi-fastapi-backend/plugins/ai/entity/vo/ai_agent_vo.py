from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class AiAgentSessionCreateModel(BaseModel):
    """为当前用户的默认智能体创建聊天会话的请求参数。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    agent_id: str | None = Field(default=None, description='AgentScope代理ID')
    model_id: int = Field(description='AI模型主键')
    name: str | None = Field(default=None, description='会话名称')


class AiAgentChatModel(BaseModel):
    """向已有会话发送用户消息的请求参数。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    agent_id: str = Field(description='AgentScope代理ID')
    session_id: str = Field(description='AgentScope会话ID')
    message: str = Field(min_length=1, max_length=20000, description='用户消息')
    message_id: str | None = Field(default=None, description='客户端消息ID')
    model_id: int | None = Field(default=None, description='当前选择的AI模型主键（用于校验并刷新会话模型配置）')


class AiAgentConfirmModel(BaseModel):
    """提交人工确认结果的请求参数。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    agent_id: str = Field(description='AgentScope代理ID')
    session_id: str = Field(description='AgentScope会话ID')
    reply_id: str = Field(description='待确认的回复ID')
    confirm_results: list[dict[str, Any]] = Field(description='ConfirmResult 列表')


class AiAgentSessionRenameModel(BaseModel):
    """更新会话标题、模型或安全权限模式的请求参数。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    name: str | None = Field(default=None, min_length=1, max_length=100, description='新的会话名称')
    model_id: int | None = Field(default=None, description='切换使用的AI模型主键')
    permission_mode: Literal['default', 'explore'] | None = Field(
        default=None,
        description='会话权限模式（default=需人工确认MCP，explore=严格只读）',
    )


class AiAgentModelSyncModel(BaseModel):
    """可选地将全量模型同步限定到指定模型ID的请求参数。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    model_ids: list[int] | None = Field(default=None, description='要同步的模型ID；为空同步全部')


class AiAgentProfileUpdateModel(BaseModel):
    """更新用户 AgentScope 智能体资料的请求参数。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    name: str | None = Field(default=None, min_length=1, max_length=100, description='智能体名称')
    system_prompt: str | None = Field(default=None, max_length=20000, description='系统提示词')
    max_iters: int | None = Field(default=None, ge=1, le=200, description='最大推理轮次')


class AiAgentMcpClientModel(BaseModel):
    """单个 MCP 客户端规格，与 AgentScope MCPClient 对应。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    name: str = Field(min_length=1, max_length=100, description='MCP名称')
    is_stateful: bool = Field(default=True, description='是否保持会话连接')
    stream_progress: bool = Field(default=False, description='是否流式上报进度')
    mcp_config: dict[str, Any] = Field(description='MCP连接配置')


class AiAgentWorkspaceMcpAddModel(BaseModel):
    """向会话工作区添加一个或多个 MCP 客户端的请求参数。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    mcps: list[AiAgentMcpClientModel] = Field(min_length=1, description='待添加的MCP客户端列表')


class AiAgentWorkspaceMcpLibraryModel(BaseModel):
    """将用户库中的 MCP 挂载到工作区的请求参数。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    mcp_ids: list[str] = Field(min_length=1, description='已安装MCP记录ID列表')


class AiAgentMcpUpdateModel(BaseModel):
    """更新用户库中已安装 MCP 的请求参数。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    name: str | None = Field(default=None, min_length=1, max_length=100, description='新的MCP名称')
    values: dict[str, Any] | None = Field(default=None, description='重渲染模板变量值')
    enabled: bool | None = Field(default=None, description='是否启用')


class AiAgentHubMcpInstallModel(BaseModel):
    """从 Hub 安装 MCP 卡片到用户库的请求参数。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    card_id: str = Field(min_length=1, description='Hub卡片ID')
    name: str | None = Field(default=None, description='安装后的名称')
    values: dict[str, Any] = Field(default_factory=dict, description='模板参数值')


class AiAgentWorkspaceSkillLibraryModel(BaseModel):
    """将用户库中的 Skill 挂载到工作区的请求参数。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    skill_ids: list[str] = Field(min_length=1, description='已安装Skill记录ID列表')


class AiAgentHubSkillInstallModel(BaseModel):
    """从 Hub 安装 Skill 卡片到用户库的请求参数。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    card_id: str = Field(min_length=1, description='Hub卡片ID')
    name: str | None = Field(default=None, description='安装后的名称')
