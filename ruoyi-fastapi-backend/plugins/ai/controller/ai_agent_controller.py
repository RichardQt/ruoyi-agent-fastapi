"""AgentScope BFF endpoints for the AI plugin."""
import asyncio
from collections.abc import AsyncGenerator
from typing import Annotated

import httpx
from fastapi import File, Form, Path, Query, Response, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import ColumnElement
from sqlalchemy.ext.asyncio import AsyncSession

from common.aspect.data_scope import DataScopeDependency
from common.aspect.db_session import DBSessionDependency
from common.aspect.interface_auth import UserInterfaceAuthDependency
from common.aspect.pre_auth import CurrentUserDependency, PreAuthDependency
from common.router import APIRouterPro
from module_admin.entity.vo.user_vo import CurrentUserModel
from plugins.ai.entity.do.ai_model_do import AiModels
from plugins.ai.entity.vo.ai_agent_vo import (
    AiAgentChatModel,
    AiAgentConfirmModel,
    AiAgentHubMcpInstallModel,
    AiAgentHubSkillInstallModel,
    AiAgentMcpUpdateModel,
    AiAgentModelSyncModel,
    AiAgentProfileUpdateModel,
    AiAgentSessionCreateModel,
    AiAgentSessionRenameModel,
    AiAgentWorkspaceMcpAddModel,
    AiAgentWorkspaceMcpLibraryModel,
    AiAgentWorkspaceSkillLibraryModel,
)
from plugins.ai.service.ai_agent_service import AiAgentService
from plugins.ai.service.ai_agent_sync_service import AiAgentSyncService
from plugins.ai.service.ai_model_service import AiModelService
from utils.response_util import ResponseUtil

ai_agent_controller = APIRouterPro(
    prefix='/ai/agent',
    order_num=19,
    tags=['AI管理-智能体'],
    dependencies=[PreAuthDependency()],
)


@ai_agent_controller.get(
    '/health',
    summary='AgentScope服务健康检查',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def get_agent_health() -> Response:
    """Proxy the sidecar health probe."""
    return ResponseUtil.success(data=await AiAgentService.health())


@ai_agent_controller.get(
    '/list',
    summary='获取当前用户的智能体',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def list_agents(
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    """Return the current user's default AgentScope agent."""
    detail = await AiAgentSyncService.get_user_agent_detail(query_db, current_user.user.user_id)
    return ResponseUtil.success(data={'agents': [detail], 'total': 1})


@ai_agent_controller.patch(
    '/profile/{agent_id}',
    summary='更新当前用户的智能体配置',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def update_agent_profile(
    agent_id: str,
    body: AiAgentProfileUpdateModel,
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    """Update the user's AgentScope agent name, system prompt, or max_iters."""
    data = await AiAgentSyncService.update_user_agent(
        query_db,
        current_user.user.user_id,
        agent_id,
        name=body.name,
        system_prompt=body.system_prompt,
        max_iters=body.max_iters,
    )
    return ResponseUtil.success(data=data)


@ai_agent_controller.get(
    '/model/list',
    summary='获取可用于智能体的模型',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def list_agent_models(
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    data_scope_sql: Annotated[ColumnElement, DataScopeDependency(AiModels)],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    """Return visible models with their AgentScope credential sync status."""
    del current_user
    rows = await AiAgentSyncService.list_models(query_db, data_scope_sql)
    return ResponseUtil.success(rows=rows, dict_content={'total': len(rows)})


@ai_agent_controller.post(
    '/session',
    summary='创建智能体会话',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def create_agent_session(
    body: AiAgentSessionCreateModel,
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    data_scope_sql: Annotated[ColumnElement, DataScopeDependency(AiModels)],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    """Create a session pinned to the selected model."""
    await AiModelService.check_ai_model_data_scope_services(query_db, body.model_id, data_scope_sql)
    data = await AiAgentService.create_session(
        query_db,
        current_user.user.user_id,
        body.model_id,
        name=body.name,
        agent_id=body.agent_id,
    )
    return ResponseUtil.success(data=data)


@ai_agent_controller.get(
    '/session/list',
    summary='获取智能体会话列表',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def list_agent_sessions(
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    agent_id: str | None = Query(default=None, alias='agentId', description='AgentScope代理ID'),
) -> Response:
    """List the current user's sessions for the chat rail."""
    data = await AiAgentService.list_sessions(query_db, current_user.user.user_id, agent_id)
    return ResponseUtil.success(rows=data['rows'], dict_content={'total': data['total']})


@ai_agent_controller.get(
    '/session/{session_id}/messages',
    summary='获取会话历史消息',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def get_agent_messages(
    session_id: str,
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    agent_id: str = Query(alias='agentId', description='AgentScope代理ID'),
    before: str | None = Query(default=None, description='分页游标'),
    limit: int = Query(default=50, ge=1, le=200),
) -> Response:
    """Fetch history and the SSE replay cursor."""
    data = await AiAgentService.get_messages(current_user.user.user_id, agent_id, session_id, before, limit)
    return ResponseUtil.success(data=data)


@ai_agent_controller.get(
    '/session/{session_id}/stream',
    summary='订阅会话SSE事件流',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def stream_agent_session(
    session_id: str,
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    agent_id: str = Query(alias='agentId', description='AgentScope代理ID'),
    after: str | None = Query(default=None, description='SSE重放游标'),
) -> StreamingResponse:
    """Proxy the sidecar SSE stream without buffering or caching."""
    client, response = await AiAgentService.open_stream(current_user.user.user_id, agent_id, session_id, after)

    async def generate() -> AsyncGenerator[bytes, None]:
        try:
            # 立即发送一条标准 SSE 注释帧，促使反向代理及时刷新响应头，
            # 避免空闲会话在首条事件或 30s 心跳到达前阻塞前端 SSE 建连。
            yield b': connected\n\n'
            async for chunk in response.aiter_raw():
                yield chunk
        except asyncio.CancelledError:
            raise
        except httpx.HTTPError:
            yield b'data: {"type":"CUSTOM","name":"bff_stream_error","value":{"message":"AI service stream interrupted"}}\n\n'
        finally:
            await response.aclose()
            await client.aclose()

    return StreamingResponse(
        generate(),
        media_type='text/event-stream',
        headers={
            'Cache-Control': 'no-cache, no-transform',
            'Connection': 'keep-alive',
            'X-Accel-Buffering': 'no',
        },
    )


@ai_agent_controller.post(
    '/chat',
    summary='发送智能体消息',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def send_agent_chat(
    body: AiAgentChatModel,
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    data_scope_sql: Annotated[ColumnElement, DataScopeDependency(AiModels)],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    """Ensure session model config is fresh, then queue a user message."""
    if body.model_id is not None:
        await AiModelService.check_ai_model_data_scope_services(query_db, body.model_id, data_scope_sql)
    data = await AiAgentService.send_chat(
        current_user.user.user_id,
        body.agent_id,
        body.session_id,
        body.message,
        body.message_id,
        query_db=query_db,
        model_id=body.model_id,
    )
    return ResponseUtil.success(data=data)


@ai_agent_controller.post(
    '/chat/confirm',
    summary='提交工具调用人工确认',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def confirm_agent_tools(
    body: AiAgentConfirmModel,
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    """Resume a parked reply with human-in-the-loop decisions."""
    data = await AiAgentService.confirm(
        current_user.user.user_id,
        body.agent_id,
        body.session_id,
        body.reply_id,
        body.confirm_results,
    )
    return ResponseUtil.success(data=data)


@ai_agent_controller.post(
    '/session/{session_id}/interrupt',
    summary='停止智能体回复',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def interrupt_agent_session(
    session_id: str,
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    agent_id: str = Query(alias='agentId', description='AgentScope代理ID'),
    reply_id: str | None = Query(default=None, alias='replyId', description='只中断指定回复'),
) -> Response:
    """Interrupt a running or HITL-parked reply."""
    data = await AiAgentService.interrupt(current_user.user.user_id, agent_id, session_id, reply_id)
    return ResponseUtil.success(data=data)


@ai_agent_controller.patch(
    '/session/{session_id}',
    summary='更新智能体会话配置',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def rename_agent_session(
    session_id: str,
    body: AiAgentSessionRenameModel,
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    data_scope_sql: Annotated[ColumnElement, DataScopeDependency(AiModels)],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    agent_id: str = Query(alias='agentId', description='AgentScope代理ID'),
) -> Response:
    """Update a session's title, model, or safe permission mode."""
    if body.model_id is not None:
        await AiModelService.check_ai_model_data_scope_services(query_db, body.model_id, data_scope_sql)
    data = await AiAgentService.update_session(
        query_db,
        current_user.user.user_id,
        agent_id,
        session_id,
        name=body.name,
        model_id=body.model_id,
        permission_mode=body.permission_mode,
    )
    return ResponseUtil.success(data=data)


@ai_agent_controller.delete(
    '/session/{session_id}',
    summary='删除智能体会话',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def delete_agent_session(
    session_id: str,
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    agent_id: str = Query(alias='agentId', description='AgentScope代理ID'),
) -> Response:
    """Delete a session and its sidecar state."""
    data = await AiAgentService.delete(current_user.user.user_id, agent_id, session_id)
    return ResponseUtil.success(data=data)


# ----------------------------------------------------------------------
# Workspace MCP / Skill / Files
# ----------------------------------------------------------------------


@ai_agent_controller.get(
    '/workspace/mcp',
    summary='获取当前会话工作区挂载的MCP列表',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def list_workspace_mcps(
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    agent_id: str = Query(alias='agentId', description='AgentScope代理ID'),
    session_id: str = Query(alias='sessionId', description='AgentScope会话ID'),
) -> Response:
    rows = await AiAgentService.list_workspace_mcps(current_user.user.user_id, agent_id, session_id)
    return ResponseUtil.success(rows=rows, dict_content={'total': len(rows)})


@ai_agent_controller.post(
    '/workspace/mcp',
    summary='手动配置并挂载MCP到工作区',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def add_workspace_mcps(
    body: AiAgentWorkspaceMcpAddModel,
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    agent_id: str = Query(alias='agentId', description='AgentScope代理ID'),
    session_id: str = Query(alias='sessionId', description='AgentScope会话ID'),
) -> Response:
    payload = [item.model_dump(by_alias=False) for item in body.mcps]
    data = await AiAgentService.add_workspace_mcps(current_user.user.user_id, agent_id, session_id, payload)
    return ResponseUtil.success(data=data)


@ai_agent_controller.post(
    '/workspace/mcp/from-library',
    summary='从个人MCP库挂载到工作区',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def add_workspace_mcps_from_library(
    body: AiAgentWorkspaceMcpLibraryModel,
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    agent_id: str = Query(alias='agentId', description='AgentScope代理ID'),
    session_id: str = Query(alias='sessionId', description='AgentScope会话ID'),
) -> Response:
    data = await AiAgentService.add_workspace_mcps_from_library(
        current_user.user.user_id,
        agent_id,
        session_id,
        body.mcp_ids,
    )
    return ResponseUtil.success(data=data)


@ai_agent_controller.delete(
    '/workspace/mcp/{mcp_name}',
    summary='从工作区卸载MCP',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def remove_workspace_mcp(
    mcp_name: str,
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    agent_id: str = Query(alias='agentId', description='AgentScope代理ID'),
    session_id: str = Query(alias='sessionId', description='AgentScope会话ID'),
) -> Response:
    data = await AiAgentService.remove_workspace_mcp(current_user.user.user_id, agent_id, session_id, mcp_name)
    return ResponseUtil.success(data=data)


@ai_agent_controller.get(
    '/workspace/skill',
    summary='获取当前会话工作区挂载的Skill列表',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def list_workspace_skills(
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    agent_id: str = Query(alias='agentId', description='AgentScope代理ID'),
    session_id: str = Query(alias='sessionId', description='AgentScope会话ID'),
) -> Response:
    rows = await AiAgentService.list_workspace_skills(current_user.user.user_id, agent_id, session_id)
    return ResponseUtil.success(rows=rows, dict_content={'total': len(rows)})


@ai_agent_controller.post(
    '/workspace/skill/upload',
    summary='上传本地Skill文件夹到工作区',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def upload_workspace_skill(
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    agent_id: str = Query(alias='agentId', description='AgentScope代理ID'),
    session_id: str = Query(alias='sessionId', description='AgentScope会话ID'),
    manifest: str = Form(description='文件清单 JSON'),
    files: list[UploadFile] = File(description='文件夹内的文件列表'),
) -> Response:
    data = await AiAgentService.upload_workspace_skill(
        current_user.user.user_id,
        agent_id,
        session_id,
        manifest,
        files,
    )
    return ResponseUtil.success(data=data)


@ai_agent_controller.post(
    '/workspace/skill/from-library',
    summary='从个人Skill库挂载到工作区',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def add_workspace_skills_from_library(
    body: AiAgentWorkspaceSkillLibraryModel,
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    agent_id: str = Query(alias='agentId', description='AgentScope代理ID'),
    session_id: str = Query(alias='sessionId', description='AgentScope会话ID'),
) -> Response:
    data = await AiAgentService.add_workspace_skills_from_library(
        current_user.user.user_id,
        agent_id,
        session_id,
        body.skill_ids,
    )
    return ResponseUtil.success(data=data)


@ai_agent_controller.delete(
    '/workspace/skill/{skill_name}',
    summary='从工作区卸载Skill',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def remove_workspace_skill(
    skill_name: str,
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    agent_id: str = Query(alias='agentId', description='AgentScope代理ID'),
    session_id: str = Query(alias='sessionId', description='AgentScope会话ID'),
) -> Response:
    data = await AiAgentService.remove_workspace_skill(current_user.user.user_id, agent_id, session_id, skill_name)
    return ResponseUtil.success(data=data)


@ai_agent_controller.get(
    '/workspace/directories',
    summary='浏览工作区目录（只读）',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def list_workspace_directories(
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    agent_id: str = Query(alias='agentId', description='AgentScope代理ID'),
    session_id: str = Query(alias='sessionId', description='AgentScope会话ID'),
    path: str = Query(default='', description='目录路径，为空表示工作区根目录'),
) -> Response:
    data = await AiAgentService.list_workspace_directories(current_user.user.user_id, agent_id, session_id, path)
    return ResponseUtil.success(data=data)


@ai_agent_controller.get(
    '/workspace/files/text',
    summary='只读预览工作区文本文件',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def read_workspace_text(
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    agent_id: str = Query(alias='agentId', description='AgentScope代理ID'),
    session_id: str = Query(alias='sessionId', description='AgentScope会话ID'),
    path: str = Query(description='文件路径'),
) -> Response:
    data = await AiAgentService.read_workspace_text(current_user.user.user_id, agent_id, session_id, path)
    return ResponseUtil.success(data=data)


# ----------------------------------------------------------------------
# Personal MCP / Skill Libraries & Public Hubs
# ----------------------------------------------------------------------


@ai_agent_controller.get(
    '/mcp/list',
    summary='获取个人已安装MCP库',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def list_mcp_library(
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    rows = await AiAgentService.list_mcp_library(current_user.user.user_id)
    return ResponseUtil.success(rows=rows, dict_content={'total': len(rows)})


@ai_agent_controller.patch(
    '/mcp/{mcp_id}',
    summary='更新已安装MCP配置',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def update_mcp_library(
    mcp_id: str,
    body: AiAgentMcpUpdateModel,
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    data = await AiAgentService.update_mcp_library(
        current_user.user.user_id,
        mcp_id,
        body.model_dump(exclude_unset=True, by_alias=False),
    )
    return ResponseUtil.success(data=data)


@ai_agent_controller.delete(
    '/mcp/{mcp_id}',
    summary='从个人MCP库删除',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def remove_mcp_library(
    mcp_id: str,
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    data = await AiAgentService.remove_mcp_library(current_user.user.user_id, mcp_id)
    return ResponseUtil.success(data=data)


@ai_agent_controller.get(
    '/hub/mcp',
    summary='获取可用MCP市场列表',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def list_mcp_hubs(
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    rows = await AiAgentService.list_mcp_hubs(current_user.user.user_id)
    return ResponseUtil.success(rows=rows, dict_content={'total': len(rows)})


@ai_agent_controller.get(
    '/hub/mcp/{hub_id}/cards',
    summary='搜索/浏览MCP市场卡片',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def list_mcp_hub_cards(
    hub_id: str,
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    q: str | None = Query(default=None),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=200),
) -> Response:
    data = await AiAgentService.list_mcp_hub_cards(current_user.user.user_id, hub_id, q=q, cursor=cursor, limit=limit)
    return ResponseUtil.success(data=data)


@ai_agent_controller.get(
    '/hub/mcp/{hub_id}/card',
    summary='获取MCP卡片详情',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def get_mcp_hub_card(
    hub_id: str,
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    card_id: str = Query(alias='cardId', description='MCP卡片ID'),
) -> Response:
    data = await AiAgentService.get_mcp_hub_card(current_user.user.user_id, hub_id, card_id)
    return ResponseUtil.success(data=data)


@ai_agent_controller.post(
    '/hub/mcp/{hub_id}/install',
    summary='安装MCP卡片到个人库',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def install_mcp_hub_card(
    hub_id: str,
    body: AiAgentHubMcpInstallModel,
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    data = await AiAgentService.install_mcp_hub_card(
        current_user.user.user_id,
        hub_id,
        body.card_id,
        name=body.name,
        values=body.values,
    )
    return ResponseUtil.success(data=data)


@ai_agent_controller.get(
    '/skill/list',
    summary='获取个人已安装Skill库',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def list_skill_library(
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    rows = await AiAgentService.list_skill_library(current_user.user.user_id)
    return ResponseUtil.success(rows=rows, dict_content={'total': len(rows)})


@ai_agent_controller.get(
    '/skill/{skill_id}',
    summary='获取已安装Skill详情',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def get_skill_library_detail(
    skill_id: str,
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    data = await AiAgentService.get_skill_library_detail(current_user.user.user_id, skill_id)
    return ResponseUtil.success(data=data)


@ai_agent_controller.delete(
    '/skill/{skill_id}',
    summary='从个人Skill库删除',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def remove_skill_library(
    skill_id: str,
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    data = await AiAgentService.remove_skill_library(current_user.user.user_id, skill_id)
    return ResponseUtil.success(data=data)


@ai_agent_controller.get(
    '/hub/skill',
    summary='获取可用Skill市场列表',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def list_skill_hubs(
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    rows = await AiAgentService.list_skill_hubs(current_user.user.user_id)
    return ResponseUtil.success(rows=rows, dict_content={'total': len(rows)})


@ai_agent_controller.get(
    '/hub/skill/{hub_id}/cards',
    summary='搜索/浏览Skill市场卡片',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def list_skill_hub_cards(
    hub_id: str,
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    q: str | None = Query(default=None),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=200),
) -> Response:
    data = await AiAgentService.list_skill_hub_cards(current_user.user.user_id, hub_id, q=q, cursor=cursor, limit=limit)
    return ResponseUtil.success(data=data)


@ai_agent_controller.get(
    '/hub/skill/{hub_id}/card',
    summary='获取Skill卡片详情',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def get_skill_hub_card(
    hub_id: str,
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    card_id: str = Query(alias='cardId', description='Skill卡片ID'),
) -> Response:
    data = await AiAgentService.get_skill_hub_card(current_user.user.user_id, hub_id, card_id)
    return ResponseUtil.success(data=data)


@ai_agent_controller.post(
    '/hub/skill/{hub_id}/install',
    summary='安装Skill卡片到个人库',
    dependencies=[UserInterfaceAuthDependency('ai:agent:chat')],
)
async def install_skill_hub_card(
    hub_id: str,
    body: AiAgentHubSkillInstallModel,
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    data = await AiAgentService.install_skill_hub_card(
        current_user.user.user_id,
        hub_id,
        body.card_id,
        name=body.name,
    )
    return ResponseUtil.success(data=data)


# ----------------------------------------------------------------------
# Model Test / Sync
# ----------------------------------------------------------------------


@ai_agent_controller.post(
    '/model/test/{model_id}',
    summary='测试AI模型连通性',
    dependencies=[UserInterfaceAuthDependency('ai:model:test')],
)
async def test_agent_model(
    model_id: Annotated[int, Path(description='模型ID')],
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    data_scope_sql: Annotated[ColumnElement, DataScopeDependency(AiModels)],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    """Sync the model credential and send a one-token probe."""
    if not current_user.user.admin:
        await AiModelService.check_ai_model_data_scope_services(query_db, model_id, data_scope_sql)
    data = await AiAgentSyncService.test_model(query_db, model_id)
    return ResponseUtil.success(data=data)


@ai_agent_controller.post(
    '/model/sync',
    summary='同步AI模型到AgentScope',
    dependencies=[UserInterfaceAuthDependency('ai:agent:sync')],
)
async def sync_agent_models(
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    data_scope_sql: Annotated[ColumnElement, DataScopeDependency(AiModels)],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
    body: AiAgentModelSyncModel | None = None,
) -> Response:
    """Sync enabled visible models to AgentScope credentials."""
    del current_user
    data = await AiAgentSyncService.sync_all(
        query_db,
        data_scope_sql,
        body.model_ids if body is not None else None,
    )
    return ResponseUtil.success(data=data)


@ai_agent_controller.get(
    '/model/sync/status',
    summary='获取AI模型同步状态',
    dependencies=[UserInterfaceAuthDependency('ai:agent:sync')],
)
async def get_agent_model_sync_status(
    query_db: Annotated[AsyncSession, DBSessionDependency()],
    data_scope_sql: Annotated[ColumnElement, DataScopeDependency(AiModels)],
    current_user: Annotated[CurrentUserModel, CurrentUserDependency()],
) -> Response:
    """Return the current credential sync state for visible models."""
    del current_user
    rows = await AiAgentSyncService.list_models(query_db, data_scope_sql)
    return ResponseUtil.success(rows=rows, dict_content={'total': len(rows)})
