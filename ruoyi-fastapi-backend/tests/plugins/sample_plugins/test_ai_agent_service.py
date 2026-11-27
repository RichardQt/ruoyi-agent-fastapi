"""Tests for BFF session model reconciliation, workspace confinement, and MCP/Skill proxying."""
import io
import json
from collections.abc import AsyncGenerator
from http import HTTPStatus
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import HTTPException, UploadFile

from plugins.ai.config import AiServiceSettings
from plugins.ai.controller.ai_agent_controller import stream_agent_session
from plugins.ai.service.ai_agent_client import AiAgentClient
from plugins.ai.service.ai_agent_service import (
    MAX_SKILL_UPLOAD_BYTES,
    AiAgentService,
)


def _settings() -> AiServiceSettings:
    return AiServiceSettings(
        base_url='http://sidecar.test',
        internal_token='internal-token',
        platform_owner_id='ruoyi:platform',
        connect_timeout=2,
        request_timeout=5,
    )


def _fake_db(model_row: object, bindings: list | None = None) -> AsyncMock:
    db = AsyncMock()
    result = SimpleNamespace(scalars=lambda: SimpleNamespace(first=lambda: model_row))
    db.execute = AsyncMock(return_value=result)
    return db


@pytest.mark.asyncio
async def test_send_chat_reconciles_stale_session_chat_model_config(monkeypatch: pytest.MonkeyPatch) -> None:
    """当模型在模型管理由 OpenAI 改为 OpenAIResponses 后，旧会话发送消息应先同步 PATCH 再入队 /chat/。"""
    calls: list[tuple[str, str, dict | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content) if request.content else None
        calls.append((request.method, request.url.path, body))
        if request.method == 'GET' and request.url.path == '/sessions/':
            return httpx.Response(
                200,
                json={
                    'sessions': [
                        {
                            'session': {
                                'id': 'sess-1',
                                'agent_id': 'agent-1',
                                'config': {
                                    'chat_model_config': {
                                        'type': 'openai_credential',
                                        'credential_id': 'cred-2',
                                        'model': 'deepseek-v4',
                                        'model_class': '',
                                        'parameters': {},
                                    }
                                },
                            }
                        }
                    ]
                },
            )
        if request.method == 'PATCH' and request.url.path == '/sessions/sess-1':
            return httpx.Response(200, json={'session': {'id': 'sess-1'}})
        if request.method == 'POST' and request.url.path == '/chat/':
            return httpx.Response(200, json={'status': 'queued', 'queue_item_id': 'q-1'})
        raise AssertionError(f'Unexpected request: {request.method} {request.url.path}')

    client = AiAgentClient(settings=_settings(), transport=httpx.MockTransport(handler))
    model = SimpleNamespace(
        model_id=2,
        model_code='deepseek-v4',
        provider='OpenAIResponses',
        model_type='chat',
        status='0',
        temperature=0.3,
        max_tokens=None,
    )
    binding = SimpleNamespace(
        model_id=2,
        credential_id='cred-2',
        credential_type='openai_credential',
        model_class='openai_response',
    )
    db = _fake_db(model)

    monkeypatch.setattr(AiAgentService, 'client', client)
    monkeypatch.setattr(AiAgentService.sync_service, 'ensure_model_binding', AsyncMock(return_value=binding))

    result = await AiAgentService.send_chat(
        1,
        'agent-1',
        'sess-1',
        'hello',
        query_db=db,
        model_id=2,
    )

    assert result['status'] == 'queued'
    assert [(m, p) for m, p, _ in calls] == [
        ('GET', '/sessions/'),
        ('PATCH', '/sessions/sess-1'),
        ('POST', '/chat/'),
    ]
    patch_body = calls[1][2]
    assert patch_body == {
        'chat_model_config': {
            'type': 'openai_credential',
            'credential_id': 'cred-2',
            'model': 'deepseek-v4',
            'model_class': 'openai_response',
            'parameters': {'temperature': 0.3},
        }
    }


DEEPSEEK_MODEL_ID = 3


@pytest.mark.asyncio
async def test_update_session_switches_model_and_permission_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    """PATCH 会话接口应同时支持切换模型与权限模式并返回最新视图。"""
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured['body'] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                'session': {
                    'id': 'sess-1',
                    'agent_id': 'agent-1',
                    'config': {
                        'name': '新名称',
                        'chat_model_config': {
                            'type': 'deepseek_credential',
                            'credential_id': 'cred-3',
                            'model': 'deepseek-chat',
                            'model_class': '',
                            'parameters': {},
                        },
                    },
                    'state': {'permission_context': {'mode': 'explore'}},
                },
                'is_running': False,
                'status': 'idle',
            },
        )

    client = AiAgentClient(settings=_settings(), transport=httpx.MockTransport(handler))
    model = SimpleNamespace(
        model_id=DEEPSEEK_MODEL_ID,
        model_code='deepseek-chat',
        provider='DeepSeek',
        model_type='chat',
        status='0',
        temperature=None,
        max_tokens=None,
    )
    binding = SimpleNamespace(
        model_id=DEEPSEEK_MODEL_ID,
        credential_id='cred-3',
        credential_type='deepseek_credential',
        model_class='',
    )
    db = _fake_db(model)

    monkeypatch.setattr(AiAgentService, 'client', client)
    monkeypatch.setattr(AiAgentService.sync_service, 'ensure_model_binding', AsyncMock(return_value=binding))
    monkeypatch.setattr(
        'plugins.ai.service.ai_agent_service.AiAgentDao.list_bindings',
        AsyncMock(return_value=[binding]),
    )

    view = await AiAgentService.update_session(
        db,
        1,
        'agent-1',
        'sess-1',
        name='新名称',
        model_id=DEEPSEEK_MODEL_ID,
        permission_mode='explore',
    )

    assert captured['body']['name'] == '新名称'
    assert captured['body']['permission_mode'] == 'explore'
    assert captured['body']['chat_model_config']['credential_id'] == 'cred-3'
    assert view['modelId'] == DEEPSEEK_MODEL_ID
    assert view['modelCode'] == 'deepseek-chat'
    assert view['permissionMode'] == 'explore'


@pytest.mark.asyncio
@pytest.mark.parametrize(
    'bad_path',
    ['../secret', 'skills/../../etc', '/etc/passwd', 'C:\\Windows\\System32', 'foo\x00bar'],
)
async def test_workspace_directory_rejects_path_traversal(
    monkeypatch: pytest.MonkeyPatch,
    bad_path: str,
) -> None:
    """工作区目录浏览必须拒绝绝对路径、父级跳转和空字节注入。"""

    def handler(_: httpx.Request) -> httpx.Response:  # pragma: no cover - must reject before request
        raise AssertionError('sidecar should not be called for unsafe path')

    client = AiAgentClient(settings=_settings(), transport=httpx.MockTransport(handler))
    monkeypatch.setattr(AiAgentService, 'client', client)

    with pytest.raises(HTTPException) as exc_info:
        await AiAgentService.list_workspace_directories(1, 'agent-1', 'sess-1', bad_path)

    assert exc_info.value.status_code in (HTTPStatus.FORBIDDEN, HTTPStatus.UNPROCESSABLE_ENTITY)


@pytest.mark.asyncio
async def test_workspace_directory_rejects_symlink_escape_and_hides_host_root(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """若工作区内软链接指向根外，BFF 应拒绝并始终向前端隐藏宿主机绝对路径。"""

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.params.get('path', '')
        if path == '':
            return httpx.Response(200, json={'path': '/srv/ws/agent-1', 'entries': [{'name': 'skills', 'is_dir': True}]})
        if path == 'skills':
            return httpx.Response(200, json={'path': '/srv/ws/agent-1/skills', 'entries': []})
        return httpx.Response(200, json={'path': '/etc/outside', 'entries': []})

    client = AiAgentClient(settings=_settings(), transport=httpx.MockTransport(handler))
    monkeypatch.setattr(AiAgentService, 'client', client)

    safe_listing = await AiAgentService.list_workspace_directories(1, 'agent-1', 'sess-1', 'skills')
    assert safe_listing == {'path': 'skills', 'entries': []}

    with pytest.raises(HTTPException) as exc_info:
        await AiAgentService.list_workspace_directories(1, 'agent-1', 'sess-1', 'escape_link')
    assert exc_info.value.status_code == HTTPStatus.FORBIDDEN


@pytest.mark.asyncio
async def test_upload_workspace_skill_enforces_size_limit_and_non_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    """Skill 文件夹上传应校验非空及 20MB 体积上限。"""
    client = AiAgentClient(settings=_settings(), transport=httpx.MockTransport(lambda _: httpx.Response(201)))
    monkeypatch.setattr(AiAgentService, 'client', client)

    with pytest.raises(HTTPException) as empty_exc:
        await AiAgentService.upload_workspace_skill(1, 'a1', 's1', '{"entries":[]}', [])
    assert empty_exc.value.status_code == HTTPStatus.UNPROCESSABLE_ENTITY

    oversized = UploadFile(file=io.BytesIO(b'x' * (MAX_SKILL_UPLOAD_BYTES + 1)), filename='demo/big.bin')
    with pytest.raises(HTTPException) as size_exc:
        await AiAgentService.upload_workspace_skill(1, 'a1', 's1', '{"entries":[]}', [oversized])
    assert size_exc.value.status_code == HTTPStatus.REQUEST_ENTITY_TOO_LARGE


@pytest.mark.asyncio
async def test_stream_agent_session_emits_initial_comment_frame_immediately(monkeypatch: pytest.MonkeyPatch) -> None:
    """SSE 代理应在建连后立即输出注释帧，避免反向代理因空闲会话无首包而延迟刷新响应头。"""
    closed = {'response': False, 'client': False}

    class FakeResponse:
        async def aiter_raw(self) -> AsyncGenerator[bytes, None]:
            yield b'data: {"type":"REPLY_START"}\n\n'

        async def aclose(self) -> None:
            closed['response'] = True

    class FakeClient:
        async def aclose(self) -> None:
            closed['client'] = True

    monkeypatch.setattr(
        AiAgentService,
        'open_stream',
        AsyncMock(return_value=(FakeClient(), FakeResponse())),
    )

    user = SimpleNamespace(user=SimpleNamespace(user_id=1))
    streaming = await stream_agent_session('sess-1', current_user=user, agent_id='agent-1', after=None)

    chunks = [chunk async for chunk in streaming.body_iterator]
    assert chunks[0] == b': connected\n\n'
    assert chunks[1] == b'data: {"type":"REPLY_START"}\n\n'
    assert closed == {'response': True, 'client': True}
