import os
import re
from http import HTTPStatus
from pathlib import Path, PurePosixPath
from typing import Any, cast
from urllib.parse import quote
from uuid import uuid4

import httpx
from fastapi import HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from exceptions.exception import ServiceException
from plugins.ai.dao.ai_agent_dao import AiAgentDao
from plugins.ai.entity.do.ai_agent_do import AiAgentModelBinding
from plugins.ai.entity.do.ai_model_do import AiModels
from plugins.ai.service.ai_agent_client import AiAgentClient, ai_agent_client, user_identity
from plugins.ai.service.ai_agent_mapping import build_chat_model_config
from plugins.ai.service.ai_agent_sync_service import AiAgentSyncService
from utils.time_util import TimezoneUtil

MAX_SKILL_UPLOAD_BYTES = 20 * 1024 * 1024
_WINDOWS_DRIVE_RE = re.compile(r'^[A-Za-z]:')


def _sanitize_workspace_relative_path(raw_path: str | None, *, allow_empty: bool = True) -> str:
    """
    将工作区浏览路径限制为干净的相对子路径。

    :param raw_path: 用户提交的原始工作区路径
    :param allow_empty: 是否允许规范化结果为空路径
    :return: 规范化后的相对路径
    :raises HTTPException: 路径包含非法字符、为空或越出工作区范围时抛出
    """
    text = (raw_path or '').strip()
    if '\x00' in text:
        raise HTTPException(status_code=422, detail='工作区路径包含非法字符')
    normalized = text.replace('\\', '/')
    if not normalized:
        if not allow_empty:
            raise HTTPException(status_code=422, detail='工作区文件路径不能为空')
        return ''
    if normalized.startswith('/') or _WINDOWS_DRIVE_RE.match(normalized):
        raise HTTPException(status_code=403, detail='仅允许访问当前会话工作区内的相对路径')
    parts = [part for part in PurePosixPath(normalized).parts if part not in ('', '.')]
    if any(part == '..' for part in parts):
        raise HTTPException(status_code=403, detail='禁止越级访问工作区目录')
    clean = '/'.join(parts)
    if not clean and not allow_empty:
        raise HTTPException(status_code=422, detail='工作区文件路径不能为空')
    return clean


def _is_within_workspace_root(root_path: str, target_path: str) -> bool:
    """
    校验解析后的目标路径是否位于工作区根目录内。

    :param root_path: 工作区根目录路径
    :param target_path: 待校验的目标路径
    :return: 目标路径位于工作区根目录内时为真
    """
    root_raw = (root_path or '').strip()
    target_raw = (target_path or '').strip()
    if not root_raw or not target_raw:
        return False
    root_norm = root_raw.replace('\\', '/').rstrip('/')
    target_norm = target_raw.replace('\\', '/').rstrip('/')
    if os.name == 'nt' or _WINDOWS_DRIVE_RE.match(root_norm):
        root_cmp = root_norm.lower()
        target_cmp = target_norm.lower()
    else:
        root_cmp = root_norm
        target_cmp = target_norm
    if target_cmp != root_cmp and not target_cmp.startswith(f'{root_cmp}/'):
        return False
    root_local = Path(root_raw)
    target_local = Path(target_raw)
    if root_local.exists() and target_local.exists():
        try:
            return target_local.resolve().is_relative_to(root_local.resolve())
        except OSError:
            return False
    return True


def _ensure_dict(data: dict[str, Any] | list[Any] | None) -> dict[str, Any]:
    """
    将侧车响应体收窄为字典类型，异常载荷降级为空字典。

    :param data: 侧车接口解析后的响应体
    :return: 字典形式的响应体
    """
    return data if isinstance(data, dict) else {}


def _credential_model_map(bindings: list[AiAgentModelBinding]) -> dict[str, int]:
    """
    构建凭证标识到模型标识的映射。

    :param bindings: 凭证绑定记录列表
    :return: 凭证标识到模型标识的映射字典
    """
    mapping: dict[str, int] = {}
    for binding in bindings:
        credential_id: Any = binding.credential_id
        model_id: Any = binding.model_id
        if credential_id:
            mapping[str(credential_id)] = int(model_id)
    return mapping


def _normalize_chat_model_config(config: dict[str, Any] | None) -> dict[str, Any]:
    """
    规范化会话的模型配置字典。

    :param config: 会话当前的模型配置字典，可为空
    :return: 补齐默认字段后的模型配置字典
    """
    cfg = config or {}
    return {
        'type': cfg.get('type') or '',
        'credential_id': cfg.get('credential_id') or '',
        'model': cfg.get('model') or '',
        'model_class': cfg.get('model_class') or '',
        'parameters': cfg.get('parameters') or {},
    }


def _extract_session_view(
    item: dict[str, Any],
    credential_to_model: dict[str, int] | None = None,
) -> dict[str, Any]:
    """
    将侧车会话条目转换为前端视图字典。

    :param item: 侧车返回的会话条目
    :param credential_to_model: 凭证标识到模型标识的映射
    :return: 归一化后的会话视图字典
    """
    session = item.get('session') or item
    config = session.get('config') or {}
    model_config = config.get('chat_model_config') or {}
    state = session.get('state') or {}
    perm_ctx = state.get('permission_context') or {}
    tasks_ctx = state.get('tasks_context') or {}
    credential_id = model_config.get('credential_id')
    model_id = (credential_to_model or {}).get(credential_id) if credential_id else None
    return {
        'sessionId': session.get('id'),
        'agentId': session.get('agent_id'),
        'title': config.get('name'),
        'status': item.get('status') if 'session' in item else None,
        'isRunning': item.get('is_running', False) if 'session' in item else False,
        'modelId': model_id,
        'modelCode': model_config.get('model'),
        'modelClass': model_config.get('model_class') or '',
        'permissionMode': perm_ctx.get('mode') or 'default',
        'tasksContext': tasks_ctx if tasks_ctx else None,
        'permissionContext': perm_ctx if perm_ctx else None,
        'createdAt': session.get('created_at'),
        'updatedAt': session.get('updated_at'),
    }


class AiAgentService:
    """
    AgentScope 侧车会话、对话、工作区与 Hub 接口的编排层。

    :ivar client: 侧车 HTTP 客户端实例
    :ivar sync_service: 模型绑定与用户 Agent 同步服务
    """

    client: AiAgentClient = ai_agent_client
    sync_service = AiAgentSyncService

    @classmethod
    async def _get_model(cls, query_db: AsyncSession, model_id: int) -> AiModels:
        """
        按标识加载可用模型。

        :param query_db: 数据库会话
        :param model_id: 模型标识
        :return: 模型记录
        :raises ServiceException: 模型不存在或已停用时抛出
        """
        model = (await query_db.execute(select(AiModels).where(AiModels.model_id == model_id))).scalars().first()
        if model is None:
            raise ServiceException(message='AI模型不存在', msg_key='ai.model.missing', domain='plugin.ai')
        if model.status != '0':
            raise ServiceException(message='模型已停用', msg_key='ai.model.disabled', domain='plugin.ai')
        return model

    @classmethod
    async def create_session(
        cls,
        query_db: AsyncSession,
        user_id: int,
        model_id: int,
        name: str | None = None,
        agent_id: str | None = None,
    ) -> dict[str, Any]:
        """
        创建绑定所选模型的会话。

        :param query_db: 数据库会话
        :param user_id: 用户标识
        :param model_id: 模型标识
        :param name: 会话名称，为空时使用默认标题
        :param agent_id: 目标 Agent 标识，为空时使用用户专属 Agent
        :return: 新会话的视图字典
        :raises HTTPException: 侧车接口调用失败时抛出
        """
        model = await cls._get_model(query_db, model_id)
        binding = await cls.sync_service.ensure_model_binding(query_db, model.model_id)
        profile = await cls.sync_service.ensure_user_agent(query_db, user_id)
        target_agent_id = agent_id or profile.agentscope_agent_id
        chat_model_config = build_chat_model_config(binding, model)
        payload = {
            'agent_id': target_agent_id,
            'chat_model_config': chat_model_config,
        }
        if name:
            payload['name'] = name

        identity = user_identity(user_id)
        try:
            data = await cls.client.request('POST', '/sessions/', user_id=identity, json=payload)
        except HTTPException as exc:
            if exc.status_code != HTTPStatus.NOT_FOUND:
                raise
            # 侧车重启或清库后，credential 与 agent 都可能失步；同步修复后再重试一次。
            binding = await cls.sync_service.ensure_model_binding(query_db, model.model_id, force=True)
            if not agent_id or agent_id == profile.agentscope_agent_id:
                profile = await cls.sync_service.recreate_user_agent(query_db, profile, user_id)
                target_agent_id = profile.agentscope_agent_id
            payload['agent_id'] = target_agent_id
            payload['chat_model_config'] = build_chat_model_config(binding, model)
            data = await cls.client.request('POST', '/sessions/', user_id=identity, json=payload)

        data = _ensure_dict(data)
        return {
            'sessionId': data['session_id'],
            'agentId': target_agent_id,
            'modelId': model.model_id,
            'modelCode': model.model_code,
            'modelClass': binding.model_class or '',
            'permissionMode': 'default',
            'title': name or '新对话',
        }

    @classmethod
    async def list_sessions(cls, query_db: AsyncSession, user_id: int, agent_id: str | None = None) -> dict[str, Any]:
        """
        列出用户会话并按对话栏格式归一化。

        :param query_db: 数据库会话
        :param user_id: 用户标识
        :param agent_id: 目标 Agent 标识，为空时使用用户专属 Agent
        :return: 包含会话列表与总数的字典
        :raises HTTPException: 侧车接口调用失败时抛出
        """
        profile = await cls.sync_service.ensure_user_agent(query_db, user_id)
        target_agent_id = agent_id or profile.agentscope_agent_id
        identity = user_identity(user_id)
        params = {'agent_id': target_agent_id, 'limit': 100}
        try:
            data = await cls.client.request('GET', '/sessions/', user_id=identity, params=params)
        except HTTPException as exc:
            if exc.status_code != HTTPStatus.NOT_FOUND:
                raise
            profile = await cls.sync_service.recreate_user_agent(query_db, profile, user_id)
            target_agent_id = profile.agentscope_agent_id
            params['agent_id'] = target_agent_id
            data = await cls.client.request('GET', '/sessions/', user_id=identity, params=params)

        data = _ensure_dict(data)
        bindings = await AiAgentDao.list_bindings(query_db)
        credential_to_model = _credential_model_map(bindings)
        rows = [_extract_session_view(item, credential_to_model) for item in data.get('sessions', [])]
        return {'rows': rows, 'total': data.get('total', len(rows))}

    @classmethod
    async def get_messages(
        cls,
        user_id: int,
        agent_id: str,
        session_id: str,
        before: str | None = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        """
        获取会话历史消息与重放游标。

        :param user_id: 用户标识
        :param agent_id: Agent 标识
        :param session_id: 会话标识
        :param before: 分页游标，仅返回其之前的消息
        :param limit: 单次返回的最大消息数
        :return: 包含消息列表与游标信息的字典
        """
        params = {'agent_id': agent_id, 'limit': limit}
        if before:
            params['before'] = before
        data = await cls.client.request(
            'GET',
            f'/sessions/{session_id}/messages',
            user_id=user_identity(user_id),
            params=params,
        )
        data = _ensure_dict(data)
        return {
            'messages': data.get('messages', []),
            'eventCursor': data.get('event_cursor'),
            'isRunning': data.get('is_running', False),
            'hasMore': data.get('has_more', False),
        }

    @classmethod
    async def _sync_session_model_before_chat(
        cls,
        query_db: AsyncSession,
        user_id: int,
        agent_id: str,
        session_id: str,
        model_id: int | None,
    ) -> None:
        """
        在对话前对齐侧车会话的 ``chat_model_config`` 与 ``ai_models``。

        :param query_db: 数据库会话
        :param user_id: 用户标识
        :param agent_id: Agent 标识
        :param session_id: 会话标识
        :param model_id: 期望使用的模型标识，为空时按现有凭证推断
        :raises HTTPException: 侧车接口调用失败时抛出
        """
        identity = user_identity(user_id)
        listing = await cls.client.request(
            'GET',
            '/sessions/',
            user_id=identity,
            params={'agent_id': agent_id, 'limit': 200},
        )
        session_entry = None
        for item in _ensure_dict(listing).get('sessions', []):
            sess = item.get('session') or {}
            if sess.get('id') == session_id:
                session_entry = sess
                break

        current_cfg = ((session_entry or {}).get('config') or {}).get('chat_model_config') or {}
        target_model_id = model_id
        if target_model_id is None and current_cfg.get('credential_id'):
            for binding in await AiAgentDao.list_bindings(query_db):
                if binding.credential_id == current_cfg.get('credential_id'):
                    target_model_id = cast('int', binding.model_id)
                    break

        if target_model_id is None:
            return

        model = await cls._get_model(query_db, target_model_id)
        binding = await cls.sync_service.ensure_model_binding(query_db, model.model_id)
        expected_cfg = build_chat_model_config(binding, model)

        if _normalize_chat_model_config(current_cfg) == _normalize_chat_model_config(expected_cfg):
            return

        try:
            await cls.client.request(
                'PATCH',
                f'/sessions/{session_id}',
                user_id=identity,
                params={'agent_id': agent_id},
                json={'chat_model_config': expected_cfg},
            )
        except HTTPException as exc:
            # 会话正在执行回复时（409）不可修改配置；本次复用运行中快照即可。
            if exc.status_code == HTTPStatus.CONFLICT:
                return
            # 侧车清库或凭证重建导致 404 时，强制重建凭证再重试一次。
            if exc.status_code == HTTPStatus.NOT_FOUND and 'credential' in str(exc.detail or '').lower():
                binding = await cls.sync_service.ensure_model_binding(query_db, model.model_id, force=True)
                expected_cfg = build_chat_model_config(binding, model)
                await cls.client.request(
                    'PATCH',
                    f'/sessions/{session_id}',
                    user_id=identity,
                    params={'agent_id': agent_id},
                    json={'chat_model_config': expected_cfg},
                )
                return
            raise

    @classmethod
    async def send_chat(
        cls,
        user_id: int,
        agent_id: str,
        session_id: str,
        message: str,
        message_id: str | None = None,
        *,
        query_db: AsyncSession | None = None,
        model_id: int | None = None,
    ) -> dict[str, Any]:
        """
        向侧车 Agent 队列投递用户消息。

        :param user_id: 用户标识
        :param agent_id: Agent 标识
        :param session_id: 会话标识
        :param message: 用户消息文本
        :param message_id: 消息标识，为空时自动生成
        :param query_db: 数据库会话，提供时先对齐会话模型配置
        :param model_id: 期望使用的模型标识
        :return: 包含投递状态与队列条目的字典
        """
        if query_db is not None:
            await cls._sync_session_model_before_chat(query_db, user_id, agent_id, session_id, model_id)

        msg = {
            'id': message_id or str(uuid4()),
            'name': 'user',
            'role': 'user',
            'content': [{'type': 'text', 'text': message}],
            'metadata': {},
            'created_at': TimezoneUtil.utc_now().isoformat(),
        }
        data = await cls.client.request(
            'POST',
            '/chat/',
            user_id=user_identity(user_id),
            json={'agent_id': agent_id, 'session_id': session_id, 'input': msg},
        )
        data = _ensure_dict(data)
        return {
            'status': data.get('status'),
            'sessionId': session_id,
            'queueItemId': data.get('queue_item_id'),
        }

    @classmethod
    async def confirm(
        cls,
        user_id: int,
        agent_id: str,
        session_id: str,
        reply_id: str,
        confirm_results: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """
        携带人工确认结果恢复暂停的回复。

        :param user_id: 用户标识
        :param agent_id: Agent 标识
        :param session_id: 会话标识
        :param reply_id: 待确认的回复标识
        :param confirm_results: 各确认项的决策结果列表
        :return: 侧车返回的结果字典
        """
        payload = {
            'agent_id': agent_id,
            'session_id': session_id,
            'input': {
                'type': 'USER_CONFIRM_RESULT',
                'reply_id': reply_id,
                'confirm_results': confirm_results,
            },
        }
        data = await cls.client.request('POST', '/chat/', user_id=user_identity(user_id), json=payload)
        return data if isinstance(data, dict) and data else {'ok': True}

    @classmethod
    async def interrupt(
        cls,
        user_id: int,
        agent_id: str,
        session_id: str,
        reply_id: str | None = None,
    ) -> dict[str, Any]:
        """
        中断运行中或等待人工确认的回复。

        :param user_id: 用户标识
        :param agent_id: Agent 标识
        :param session_id: 会话标识
        :param reply_id: 待中断的回复标识，为空时中断当前回复
        :return: 包含会话标识的字典
        """
        params = {'agent_id': agent_id}
        if reply_id:
            params['reply_id'] = reply_id
        await cls.client.request(
            'POST',
            f'/sessions/{session_id}/interrupt',
            user_id=user_identity(user_id),
            params=params,
        )
        return {'sessionId': session_id}

    @classmethod
    async def update_session(
        cls,
        query_db: AsyncSession,
        user_id: int,
        agent_id: str,
        session_id: str,
        *,
        name: str | None = None,
        model_id: int | None = None,
        permission_mode: str | None = None,
    ) -> dict[str, Any]:
        """
        更新会话标题、绑定模型或权限模式。

        :param query_db: 数据库会话
        :param user_id: 用户标识
        :param agent_id: Agent 标识
        :param session_id: 会话标识
        :param name: 新的会话标题
        :param model_id: 新的模型标识
        :param permission_mode: 新的权限模式
        :return: 更新后的会话视图字典
        :raises HTTPException: 侧车接口调用失败时抛出
        """
        patch: dict[str, Any] = {}
        if name is not None:
            patch['name'] = name
        if permission_mode is not None:
            patch['permission_mode'] = permission_mode

        resolved_model_id = model_id
        if model_id is not None:
            model = await cls._get_model(query_db, model_id)
            binding = await cls.sync_service.ensure_model_binding(query_db, model.model_id)
            patch['chat_model_config'] = build_chat_model_config(binding, model)

        if not patch:
            return {'sessionId': session_id, 'agentId': agent_id}

        try:
            data = await cls.client.request(
                'PATCH',
                f'/sessions/{session_id}',
                user_id=user_identity(user_id),
                params={'agent_id': agent_id},
                json=patch,
            )
        except HTTPException as exc:
            if (
                exc.status_code == HTTPStatus.NOT_FOUND
                and model_id is not None
                and 'credential' in str(exc.detail or '').lower()
            ):
                model = await cls._get_model(query_db, model_id)
                binding = await cls.sync_service.ensure_model_binding(query_db, model.model_id, force=True)
                patch['chat_model_config'] = build_chat_model_config(binding, model)
                data = await cls.client.request(
                    'PATCH',
                    f'/sessions/{session_id}',
                    user_id=user_identity(user_id),
                    params={'agent_id': agent_id},
                    json=patch,
                )
            else:
                raise
        bindings = await AiAgentDao.list_bindings(query_db)
        credential_to_model = _credential_model_map(bindings)
        view = _extract_session_view(_ensure_dict(data), credential_to_model)
        if resolved_model_id is not None and view.get('modelId') is None:
            view['modelId'] = resolved_model_id
        return view

    @classmethod
    async def rename(cls, user_id: int, agent_id: str, session_id: str, name: str) -> dict[str, Any]:
        """
        重命名会话（历史遗留辅助方法）。

        :param user_id: 用户标识
        :param agent_id: Agent 标识
        :param session_id: 会话标识
        :param name: 新的会话名称
        :return: 侧车返回的结果字典
        """
        data = await cls.client.request(
            'PATCH',
            f'/sessions/{session_id}',
            user_id=user_identity(user_id),
            params={'agent_id': agent_id},
            json={'name': name},
        )
        return data if isinstance(data, dict) and data else {'ok': True}

    @classmethod
    async def delete(cls, user_id: int, agent_id: str, session_id: str) -> dict[str, Any]:
        """
        删除会话及其侧车状态。

        :param user_id: 用户标识
        :param agent_id: Agent 标识
        :param session_id: 会话标识
        :return: 包含会话标识的字典
        """
        await cls.client.request(
            'DELETE',
            f'/sessions/{session_id}',
            user_id=user_identity(user_id),
            params={'agent_id': agent_id},
        )
        return {'sessionId': session_id}

    @classmethod
    async def open_stream(
        cls,
        user_id: int,
        agent_id: str,
        session_id: str,
        after: str | None = None,
    ) -> tuple[httpx.AsyncClient, httpx.Response]:
        """
        为 BFF 控制器打开侧车 SSE 流。

        :param user_id: 用户标识
        :param agent_id: Agent 标识
        :param session_id: 会话标识
        :param after: 事件游标，仅接收其之后的事件
        :return: 异步客户端与响应对象的元组
        """
        return await cls.client.open_stream(
            user_id=user_identity(user_id),
            session_id=session_id,
            agent_id=agent_id,
            after=after,
        )

    @classmethod
    async def health(cls) -> dict[str, Any]:
        """
        代理侧车健康检查。

        :return: 侧车健康状态字典
        """
        data = await cls.client.request(
            'GET',
            '/health',
            user_id=cls.sync_service.client.settings.platform_owner_id,
        )
        return _ensure_dict(data)

    # ------------------------------------------------------------------
    # 工作区 MCP
    # ------------------------------------------------------------------

    @classmethod
    async def list_workspace_mcps(cls, user_id: int, agent_id: str, session_id: str) -> list[Any]:
        """
        列出会话工作区已挂载的 MCP 服务。

        :param user_id: 用户标识
        :param agent_id: Agent 标识
        :param session_id: 会话标识
        :return: 工作区 MCP 服务列表
        """
        data = await cls.client.request(
            'GET',
            '/workspace/mcp',
            user_id=user_identity(user_id),
            params={'agent_id': agent_id, 'session_id': session_id},
        )
        return data if isinstance(data, list) else []

    @classmethod
    async def add_workspace_mcps(
        cls,
        user_id: int,
        agent_id: str,
        session_id: str,
        mcps: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """
        向会话工作区批量挂载 MCP 服务。

        :param user_id: 用户标识
        :param agent_id: Agent 标识
        :param session_id: 会话标识
        :param mcps: 待挂载的 MCP 配置列表
        :return: 挂载成功与失败的结果字典
        :raises HTTPException: 全部挂载失败时抛出
        """
        identity = user_identity(user_id)
        added: list[str] = []
        failed: dict[str, str] = {}
        for item in mcps:
            name = str(item.get('name') or 'unknown')
            try:
                await cls.client.request(
                    'POST',
                    '/workspace/mcp',
                    user_id=identity,
                    params={'agent_id': agent_id, 'session_id': session_id},
                    json=item,
                )
                added.append(name)
            except HTTPException as exc:
                failed[name] = str(exc.detail)
        if not added and failed:
            if len(failed) == 1:
                detail = next(iter(failed.values()))
            else:
                detail = '; '.join(f'{k}: {v}' for k, v in failed.items())[:300]
            raise HTTPException(status_code=400, detail=detail)
        return {'added': added, 'failed': failed}

    @classmethod
    async def add_workspace_mcps_from_library(
        cls,
        user_id: int,
        agent_id: str,
        session_id: str,
        mcp_ids: list[str],
    ) -> dict[str, Any]:
        """
        从个人 MCP 库向会话工作区挂载 MCP 服务。

        :param user_id: 用户标识
        :param agent_id: Agent 标识
        :param session_id: 会话标识
        :param mcp_ids: 个人库中的 MCP 标识列表
        :return: 挂载成功与失败的结果字典
        """
        data = await cls.client.request(
            'POST',
            '/workspace/mcp/from-library',
            user_id=user_identity(user_id),
            params={'agent_id': agent_id, 'session_id': session_id},
            json={'mcp_ids': mcp_ids},
        )
        return data if isinstance(data, dict) else {'added': [], 'failed': {}}

    @classmethod
    async def remove_workspace_mcp(cls, user_id: int, agent_id: str, session_id: str, mcp_name: str) -> dict[str, Any]:
        """
        从会话工作区移除 MCP 服务。

        :param user_id: 用户标识
        :param agent_id: Agent 标识
        :param session_id: 会话标识
        :param mcp_name: 待移除的 MCP 名称
        :return: 包含已移除名称的字典
        """
        await cls.client.request(
            'DELETE',
            f'/workspace/mcp/{quote(mcp_name, safe="")}',
            user_id=user_identity(user_id),
            params={'agent_id': agent_id, 'session_id': session_id},
        )
        return {'name': mcp_name}

    # ------------------------------------------------------------------
    # 个人 MCP 库与 MCP Hub
    # ------------------------------------------------------------------

    @classmethod
    async def list_mcp_library(cls, user_id: int) -> list[Any]:
        """
        列出用户个人 MCP 库。

        :param user_id: 用户标识
        :return: 个人 MCP 库条目列表
        """
        data = await cls.client.request('GET', '/mcp', user_id=user_identity(user_id))
        return data if isinstance(data, list) else []

    @classmethod
    async def update_mcp_library(cls, user_id: int, mcp_id: str, body: dict[str, Any]) -> dict[str, Any]:
        """
        更新个人 MCP 库条目。

        :param user_id: 用户标识
        :param mcp_id: MCP 标识
        :param body: 待更新的字段内容
        :return: 更新后的 MCP 条目
        """
        data = await cls.client.request(
            'PATCH',
            f'/mcp/{quote(mcp_id, safe="")}',
            user_id=user_identity(user_id),
            json=body,
        )
        return data if isinstance(data, dict) else {}

    @classmethod
    async def remove_mcp_library(cls, user_id: int, mcp_id: str) -> dict[str, Any]:
        """
        从个人 MCP 库移除条目。

        :param user_id: 用户标识
        :param mcp_id: MCP 标识
        :return: 包含已移除标识的字典
        """
        await cls.client.request(
            'DELETE',
            f'/mcp/{quote(mcp_id, safe="")}',
            user_id=user_identity(user_id),
        )
        return {'id': mcp_id}

    @classmethod
    async def list_mcp_hubs(cls, user_id: int) -> list[Any]:
        """
        列出可用的 MCP Hub。

        :param user_id: 用户标识
        :return: MCP Hub 列表
        """
        data = await cls.client.request('GET', '/hub/mcp', user_id=user_identity(user_id))
        return data if isinstance(data, list) else []

    @classmethod
    async def list_mcp_hub_cards(
        cls,
        user_id: int,
        hub_id: str,
        q: str | None = None,
        cursor: str | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        """
        分页列出 MCP Hub 中的卡片。

        :param user_id: 用户标识
        :param hub_id: Hub 标识
        :param q: 搜索关键词
        :param cursor: 分页游标
        :param limit: 单次返回的最大卡片数
        :return: 包含卡片列表与下一游标的字典
        """
        params: dict[str, Any] = {'limit': limit}
        if q:
            params['q'] = q
        if cursor:
            params['cursor'] = cursor
        data = await cls.client.request(
            'GET',
            f'/hub/mcp/{quote(hub_id, safe="")}/cards',
            user_id=user_identity(user_id),
            params=params,
        )
        return data if isinstance(data, dict) else {'cards': [], 'next_cursor': None}

    @classmethod
    async def get_mcp_hub_card(cls, user_id: int, hub_id: str, card_id: str) -> dict[str, Any]:
        """
        获取 MCP Hub 卡片详情。

        :param user_id: 用户标识
        :param hub_id: Hub 标识
        :param card_id: 卡片标识
        :return: 卡片详情字典
        """
        data = await cls.client.request(
            'GET',
            f'/hub/mcp/{quote(hub_id, safe="")}/cards/{quote(card_id, safe="")}',
            user_id=user_identity(user_id),
        )
        return data if isinstance(data, dict) else {}

    @classmethod
    async def install_mcp_hub_card(
        cls,
        user_id: int,
        hub_id: str,
        card_id: str,
        *,
        name: str | None = None,
        values: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        安装 MCP Hub 卡片到个人库。

        :param user_id: 用户标识
        :param hub_id: Hub 标识
        :param card_id: 卡片标识
        :param name: 安装后的自定义名称
        :param values: 安装所需的配置值
        :return: 安装结果字典
        """
        data = await cls.client.request(
            'POST',
            f'/hub/mcp/{quote(hub_id, safe="")}/cards/{quote(card_id, safe="")}/install',
            user_id=user_identity(user_id),
            json={'name': name, 'values': values or {}},
        )
        return data if isinstance(data, dict) else {}

    # ------------------------------------------------------------------
    # 工作区技能
    # ------------------------------------------------------------------

    @classmethod
    async def list_workspace_skills(cls, user_id: int, agent_id: str, session_id: str) -> list[Any]:
        """
        列出会话工作区已挂载的技能。

        :param user_id: 用户标识
        :param agent_id: Agent 标识
        :param session_id: 会话标识
        :return: 工作区技能列表
        """
        data = await cls.client.request(
            'GET',
            '/workspace/skill',
            user_id=user_identity(user_id),
            params={'agent_id': agent_id, 'session_id': session_id},
        )
        return data if isinstance(data, list) else []

    @classmethod
    async def upload_workspace_skill(
        cls,
        user_id: int,
        agent_id: str,
        session_id: str,
        manifest: str,
        files: list[UploadFile],
    ) -> dict[str, Any]:
        """
        上传技能文件夹到会话工作区。

        :param user_id: 用户标识
        :param agent_id: Agent 标识
        :param session_id: 会话标识
        :param manifest: 技能清单内容
        :param files: 技能文件夹中的文件列表
        :return: 上传结果字典
        :raises HTTPException: 文件列表为空或总大小超出限制时抛出
        """
        if not files:
            raise HTTPException(status_code=422, detail='请选择包含 SKILL.md 的技能文件夹')
        total_bytes = 0
        multipart_files: list[tuple[str, tuple[str, bytes, str]]] = []
        for upload in files:
            content = await upload.read()
            total_bytes += len(content)
            if total_bytes > MAX_SKILL_UPLOAD_BYTES:
                raise HTTPException(status_code=413, detail='技能文件夹总大小不能超过 20 MB')
            multipart_files.append(
                (
                    'files',
                    (
                        upload.filename or 'file',
                        content,
                        upload.content_type or 'application/octet-stream',
                    ),
                ),
            )
        await cls.client.request_multipart(
            'POST',
            '/workspace/skill/upload',
            user_id=user_identity(user_id),
            params={'agent_id': agent_id, 'session_id': session_id},
            data={'manifest': manifest},
            files=multipart_files,
        )
        return {'ok': True}

    @classmethod
    async def add_workspace_skills_from_library(
        cls,
        user_id: int,
        agent_id: str,
        session_id: str,
        skill_ids: list[str],
    ) -> dict[str, Any]:
        """
        从个人技能库向会话工作区挂载技能。

        :param user_id: 用户标识
        :param agent_id: Agent 标识
        :param session_id: 会话标识
        :param skill_ids: 个人库中的技能标识列表
        :return: 挂载成功与失败的结果字典
        """
        data = await cls.client.request(
            'POST',
            '/workspace/skill/from-library',
            user_id=user_identity(user_id),
            params={'agent_id': agent_id, 'session_id': session_id},
            json={'skill_ids': skill_ids},
        )
        return data if isinstance(data, dict) else {'added': [], 'failed': {}}

    @classmethod
    async def remove_workspace_skill(
        cls, user_id: int, agent_id: str, session_id: str, skill_name: str
    ) -> dict[str, Any]:
        """
        从会话工作区移除技能。

        :param user_id: 用户标识
        :param agent_id: Agent 标识
        :param session_id: 会话标识
        :param skill_name: 待移除的技能名称
        :return: 包含已移除名称的字典
        """
        await cls.client.request(
            'DELETE',
            f'/workspace/skill/{quote(skill_name, safe="")}',
            user_id=user_identity(user_id),
            params={'agent_id': agent_id, 'session_id': session_id},
        )
        return {'name': skill_name}

    # ------------------------------------------------------------------
    # 个人技能库与技能 Hub
    # ------------------------------------------------------------------

    @classmethod
    async def list_skill_library(cls, user_id: int) -> list[Any]:
        """
        列出用户个人技能库。

        :param user_id: 用户标识
        :return: 个人技能库条目列表
        """
        data = await cls.client.request('GET', '/skill', user_id=user_identity(user_id))
        return data if isinstance(data, list) else []

    @classmethod
    async def get_skill_library_detail(cls, user_id: int, skill_id: str) -> dict[str, Any]:
        """
        获取个人技能库条目详情。

        :param user_id: 用户标识
        :param skill_id: 技能标识
        :return: 技能详情字典
        """
        data = await cls.client.request(
            'GET',
            f'/skill/{quote(skill_id, safe="")}',
            user_id=user_identity(user_id),
        )
        return data if isinstance(data, dict) else {}

    @classmethod
    async def remove_skill_library(cls, user_id: int, skill_id: str) -> dict[str, Any]:
        """
        从个人技能库移除条目。

        :param user_id: 用户标识
        :param skill_id: 技能标识
        :return: 包含已移除标识的字典
        """
        await cls.client.request(
            'DELETE',
            f'/skill/{quote(skill_id, safe="")}',
            user_id=user_identity(user_id),
        )
        return {'id': skill_id}

    @classmethod
    async def list_skill_hubs(cls, user_id: int) -> list[Any]:
        """
        列出可用的技能 Hub。

        :param user_id: 用户标识
        :return: 技能 Hub 列表
        """
        data = await cls.client.request('GET', '/hub/skill', user_id=user_identity(user_id))
        return data if isinstance(data, list) else []

    @classmethod
    async def list_skill_hub_cards(
        cls,
        user_id: int,
        hub_id: str,
        q: str | None = None,
        cursor: str | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        """
        分页列出技能 Hub 中的卡片。

        :param user_id: 用户标识
        :param hub_id: Hub 标识
        :param q: 搜索关键词
        :param cursor: 分页游标
        :param limit: 单次返回的最大卡片数
        :return: 包含卡片列表与下一游标的字典
        """
        params: dict[str, Any] = {'limit': limit}
        if q:
            params['q'] = q
        if cursor:
            params['cursor'] = cursor
        data = await cls.client.request(
            'GET',
            f'/hub/skill/{quote(hub_id, safe="")}/cards',
            user_id=user_identity(user_id),
            params=params,
        )
        return data if isinstance(data, dict) else {'cards': [], 'next_cursor': None}

    @classmethod
    async def get_skill_hub_card(cls, user_id: int, hub_id: str, card_id: str) -> dict[str, Any]:
        """
        获取技能 Hub 卡片详情。

        :param user_id: 用户标识
        :param hub_id: Hub 标识
        :param card_id: 卡片标识
        :return: 卡片详情字典
        """
        data = await cls.client.request(
            'GET',
            f'/hub/skill/{quote(hub_id, safe="")}/cards/{quote(card_id, safe="/")}',
            user_id=user_identity(user_id),
        )
        return data if isinstance(data, dict) else {}

    @classmethod
    async def install_skill_hub_card(
        cls,
        user_id: int,
        hub_id: str,
        card_id: str,
        *,
        name: str | None = None,
    ) -> dict[str, Any]:
        """
        安装技能 Hub 卡片到个人库。

        :param user_id: 用户标识
        :param hub_id: Hub 标识
        :param card_id: 卡片标识
        :param name: 安装后的自定义名称
        :return: 安装结果字典
        """
        params = {'name': name} if name else None
        data = await cls.client.request(
            'POST',
            f'/hub/skill/{quote(hub_id, safe="")}/cards/{quote(card_id, safe="/")}/install',
            user_id=user_identity(user_id),
            params=params,
        )
        return data if isinstance(data, dict) else {}

    # ------------------------------------------------------------------
    # 工作区文件（只读浏览）
    # ------------------------------------------------------------------

    @classmethod
    async def list_workspace_directories(
        cls,
        user_id: int,
        agent_id: str,
        session_id: str,
        path: str = '',
    ) -> dict[str, Any]:
        """
        列出会话工作区指定目录下的条目。

        :param user_id: 用户标识
        :param agent_id: Agent 标识
        :param session_id: 会话标识
        :param path: 工作区内的相对目录路径，为空时列出根目录
        :return: 包含目录路径与条目列表的字典
        :raises HTTPException: 目标目录越出工作区范围时抛出
        """
        rel_path = _sanitize_workspace_relative_path(path, allow_empty=True)
        identity = user_identity(user_id)
        if rel_path:
            root_data = await cls.client.request(
                'GET',
                '/workspace/directories',
                user_id=identity,
                params={'agent_id': agent_id, 'session_id': session_id, 'path': ''},
            )
            data = await cls.client.request(
                'GET',
                '/workspace/directories',
                user_id=identity,
                params={'agent_id': agent_id, 'session_id': session_id, 'path': rel_path},
            )
            root_dir = str(_ensure_dict(root_data).get('path') or '')
            target_dir = str(_ensure_dict(data).get('path') or '')
            if not _is_within_workspace_root(root_dir, target_dir):
                raise HTTPException(status_code=403, detail='禁止访问工作区之外的目录')
        else:
            data = await cls.client.request(
                'GET',
                '/workspace/directories',
                user_id=identity,
                params={'agent_id': agent_id, 'session_id': session_id, 'path': ''},
            )
        entries = _ensure_dict(data).get('entries')
        return {'path': rel_path, 'entries': entries or []}

    @classmethod
    async def read_workspace_text(
        cls,
        user_id: int,
        agent_id: str,
        session_id: str,
        path: str,
    ) -> dict[str, Any]:
        """
        读取会话工作区中的文本文件。

        :param user_id: 用户标识
        :param agent_id: Agent 标识
        :param session_id: 会话标识
        :param path: 工作区内的相对文件路径
        :return: 包含文件路径、内容与版本号的字典
        """
        rel_path = _sanitize_workspace_relative_path(path, allow_empty=False)
        data = await cls.client.request(
            'GET',
            '/workspace/files/text',
            user_id=user_identity(user_id),
            params={'agent_id': agent_id, 'session_id': session_id, 'path': rel_path},
        )
        if isinstance(data, dict):
            return {
                'path': rel_path,
                'text': data.get('text', ''),
                'revision': data.get('revision', ''),
            }
        return {'path': rel_path, 'text': '', 'revision': ''}
