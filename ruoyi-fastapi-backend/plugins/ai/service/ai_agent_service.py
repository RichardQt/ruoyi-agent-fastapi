"""Session, chat, workspace, and hub orchestration for the AgentScope BFF."""
import os
import re
from http import HTTPStatus
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import quote
from uuid import uuid4

import httpx
from fastapi import HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from exceptions.exception import ServiceException
from plugins.ai.dao.ai_agent_dao import AiAgentDao
from plugins.ai.entity.do.ai_model_do import AiModels
from plugins.ai.service.ai_agent_client import AiAgentClient, ai_agent_client, user_identity
from plugins.ai.service.ai_agent_mapping import build_chat_model_config
from plugins.ai.service.ai_agent_sync_service import AiAgentSyncService
from utils.time_util import TimezoneUtil

MAX_SKILL_UPLOAD_BYTES = 20 * 1024 * 1024
_WINDOWS_DRIVE_RE = re.compile(r'^[A-Za-z]:')


def _sanitize_workspace_relative_path(raw_path: str | None, *, allow_empty: bool = True) -> str:
    """Confine workspace browser paths to clean relative subpaths."""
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
    """Verify resolved target stays inside the resolved workspace root."""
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


def _normalize_chat_model_config(config: dict | None) -> dict:
    cfg = config or {}
    return {
        'type': cfg.get('type') or '',
        'credential_id': cfg.get('credential_id') or '',
        'model': cfg.get('model') or '',
        'model_class': cfg.get('model_class') or '',
        'parameters': cfg.get('parameters') or {},
    }


def _extract_session_view(
    item: dict,
    credential_to_model: dict[str, int] | None = None,
) -> dict:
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
    """Thin orchestration layer over the sidecar's agent/session/chat/workspace APIs."""

    client: AiAgentClient = ai_agent_client
    sync_service = AiAgentSyncService

    @classmethod
    async def _get_model(cls, query_db: AsyncSession, model_id: int) -> AiModels:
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
    ) -> dict:
        """Create a session pinned to the selected model."""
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
    async def list_sessions(cls, query_db: AsyncSession, user_id: int, agent_id: str | None = None) -> dict:
        """List the user's sessions, normalised for the chat rail."""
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

        bindings = await AiAgentDao.list_bindings(query_db)
        credential_to_model = {b.credential_id: b.model_id for b in bindings if b.credential_id}
        rows = [
            _extract_session_view(item, credential_to_model)
            for item in data.get('sessions', [])
        ]
        return {'rows': rows, 'total': data.get('total', len(rows))}

    @classmethod
    async def get_messages(
        cls,
        user_id: int,
        agent_id: str,
        session_id: str,
        before: str | None = None,
        limit: int = 50,
    ) -> dict:
        """Fetch session history and the replay cursor."""
        params = {'agent_id': agent_id, 'limit': limit}
        if before:
            params['before'] = before
        data = await cls.client.request(
            'GET',
            f'/sessions/{session_id}/messages',
            user_id=user_identity(user_id),
            params=params,
        )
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
        """Keep the sidecar session's ``chat_model_config`` aligned with ``ai_models``."""
        identity = user_identity(user_id)
        listing = await cls.client.request(
            'GET',
            '/sessions/',
            user_id=identity,
            params={'agent_id': agent_id, 'limit': 200},
        )
        session_entry = None
        for item in (listing or {}).get('sessions', []):
            sess = item.get('session') or {}
            if sess.get('id') == session_id:
                session_entry = sess
                break

        current_cfg = ((session_entry or {}).get('config') or {}).get('chat_model_config') or {}
        target_model_id = model_id
        if target_model_id is None and current_cfg.get('credential_id'):
            for binding in await AiAgentDao.list_bindings(query_db):
                if binding.credential_id == current_cfg.get('credential_id'):
                    target_model_id = binding.model_id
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
    ) -> dict:
        """Queue a user message for the sidecar agent."""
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
        confirm_results: list[dict],
    ) -> dict:
        """Resume a parked reply with human-in-the-loop decisions."""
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
        return data or {'ok': True}

    @classmethod
    async def interrupt(
        cls,
        user_id: int,
        agent_id: str,
        session_id: str,
        reply_id: str | None = None,
    ) -> dict:
        """Interrupt a running or HITL-parked reply."""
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
    ) -> dict:
        """Update session title, pinned model, or safe permission mode."""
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
        credential_to_model = {b.credential_id: b.model_id for b in bindings if b.credential_id}
        view = _extract_session_view(data or {}, credential_to_model)
        if resolved_model_id is not None and view.get('modelId') is None:
            view['modelId'] = resolved_model_id
        return view

    @classmethod
    async def rename(cls, user_id: int, agent_id: str, session_id: str, name: str) -> dict:
        """Rename a session (legacy helper)."""
        data = await cls.client.request(
            'PATCH',
            f'/sessions/{session_id}',
            user_id=user_identity(user_id),
            params={'agent_id': agent_id},
            json={'name': name},
        )
        return data or {'ok': True}

    @classmethod
    async def delete(cls, user_id: int, agent_id: str, session_id: str) -> dict:
        """Delete a session and its sidecar state."""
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
        """Open the sidecar SSE stream for the BFF controller."""
        return await cls.client.open_stream(
            user_id=user_identity(user_id),
            session_id=session_id,
            agent_id=agent_id,
            after=after,
        )

    @classmethod
    async def health(cls) -> dict:
        """Proxy the sidecar health probe."""
        return await cls.client.request(
            'GET',
            '/health',
            user_id=cls.sync_service.client.settings.platform_owner_id,
        )

    # ------------------------------------------------------------------
    # Workspace MCP
    # ------------------------------------------------------------------

    @classmethod
    async def list_workspace_mcps(cls, user_id: int, agent_id: str, session_id: str) -> list:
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
    ) -> dict:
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
    ) -> dict:
        data = await cls.client.request(
            'POST',
            '/workspace/mcp/from-library',
            user_id=user_identity(user_id),
            params={'agent_id': agent_id, 'session_id': session_id},
            json={'mcp_ids': mcp_ids},
        )
        return data if isinstance(data, dict) else {'added': [], 'failed': {}}

    @classmethod
    async def remove_workspace_mcp(cls, user_id: int, agent_id: str, session_id: str, mcp_name: str) -> dict:
        await cls.client.request(
            'DELETE',
            f'/workspace/mcp/{quote(mcp_name, safe="")}',
            user_id=user_identity(user_id),
            params={'agent_id': agent_id, 'session_id': session_id},
        )
        return {'name': mcp_name}

    # ------------------------------------------------------------------
    # Personal MCP Library & MCP Hub
    # ------------------------------------------------------------------

    @classmethod
    async def list_mcp_library(cls, user_id: int) -> list:
        data = await cls.client.request('GET', '/mcp', user_id=user_identity(user_id))
        return data if isinstance(data, list) else []

    @classmethod
    async def update_mcp_library(cls, user_id: int, mcp_id: str, body: dict[str, Any]) -> dict:
        data = await cls.client.request(
            'PATCH',
            f'/mcp/{quote(mcp_id, safe="")}',
            user_id=user_identity(user_id),
            json=body,
        )
        return data if isinstance(data, dict) else {}

    @classmethod
    async def remove_mcp_library(cls, user_id: int, mcp_id: str) -> dict:
        await cls.client.request(
            'DELETE',
            f'/mcp/{quote(mcp_id, safe="")}',
            user_id=user_identity(user_id),
        )
        return {'id': mcp_id}

    @classmethod
    async def list_mcp_hubs(cls, user_id: int) -> list:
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
    ) -> dict:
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
    async def get_mcp_hub_card(cls, user_id: int, hub_id: str, card_id: str) -> dict:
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
    ) -> dict:
        data = await cls.client.request(
            'POST',
            f'/hub/mcp/{quote(hub_id, safe="")}/cards/{quote(card_id, safe="")}/install',
            user_id=user_identity(user_id),
            json={'name': name, 'values': values or {}},
        )
        return data if isinstance(data, dict) else {}

    # ------------------------------------------------------------------
    # Workspace Skill
    # ------------------------------------------------------------------

    @classmethod
    async def list_workspace_skills(cls, user_id: int, agent_id: str, session_id: str) -> list:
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
    ) -> dict:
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
    ) -> dict:
        data = await cls.client.request(
            'POST',
            '/workspace/skill/from-library',
            user_id=user_identity(user_id),
            params={'agent_id': agent_id, 'session_id': session_id},
            json={'skill_ids': skill_ids},
        )
        return data if isinstance(data, dict) else {'added': [], 'failed': {}}

    @classmethod
    async def remove_workspace_skill(cls, user_id: int, agent_id: str, session_id: str, skill_name: str) -> dict:
        await cls.client.request(
            'DELETE',
            f'/workspace/skill/{quote(skill_name, safe="")}',
            user_id=user_identity(user_id),
            params={'agent_id': agent_id, 'session_id': session_id},
        )
        return {'name': skill_name}

    # ------------------------------------------------------------------
    # Personal Skill Library & Skill Hub
    # ------------------------------------------------------------------

    @classmethod
    async def list_skill_library(cls, user_id: int) -> list:
        data = await cls.client.request('GET', '/skill', user_id=user_identity(user_id))
        return data if isinstance(data, list) else []

    @classmethod
    async def get_skill_library_detail(cls, user_id: int, skill_id: str) -> dict:
        data = await cls.client.request(
            'GET',
            f'/skill/{quote(skill_id, safe="")}',
            user_id=user_identity(user_id),
        )
        return data if isinstance(data, dict) else {}

    @classmethod
    async def remove_skill_library(cls, user_id: int, skill_id: str) -> dict:
        await cls.client.request(
            'DELETE',
            f'/skill/{quote(skill_id, safe="")}',
            user_id=user_identity(user_id),
        )
        return {'id': skill_id}

    @classmethod
    async def list_skill_hubs(cls, user_id: int) -> list:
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
    ) -> dict:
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
    async def get_skill_hub_card(cls, user_id: int, hub_id: str, card_id: str) -> dict:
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
    ) -> dict:
        params = {'name': name} if name else None
        data = await cls.client.request(
            'POST',
            f'/hub/skill/{quote(hub_id, safe="")}/cards/{quote(card_id, safe="/")}/install',
            user_id=user_identity(user_id),
            params=params,
        )
        return data if isinstance(data, dict) else {}

    # ------------------------------------------------------------------
    # Workspace Files (Read-Only Browsing)
    # ------------------------------------------------------------------

    @classmethod
    async def list_workspace_directories(
        cls,
        user_id: int,
        agent_id: str,
        session_id: str,
        path: str = '',
    ) -> dict:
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
            root_dir = str((root_data or {}).get('path') or '')
            target_dir = str((data or {}).get('path') or '')
            if not _is_within_workspace_root(root_dir, target_dir):
                raise HTTPException(status_code=403, detail='禁止访问工作区之外的目录')
        else:
            data = await cls.client.request(
                'GET',
                '/workspace/directories',
                user_id=identity,
                params={'agent_id': agent_id, 'session_id': session_id, 'path': ''},
            )
        entries = (data or {}).get('entries') if isinstance(data, dict) else []
        return {'path': rel_path, 'entries': entries or []}

    @classmethod
    async def read_workspace_text(
        cls,
        user_id: int,
        agent_id: str,
        session_id: str,
        path: str,
    ) -> dict:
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
