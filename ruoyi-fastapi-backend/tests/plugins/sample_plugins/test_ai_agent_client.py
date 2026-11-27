"""Tests for the AgentScope HTTP/SSE client."""
import json
from http import HTTPStatus

import httpx
import pytest
from fastapi import HTTPException

from plugins.ai.config import AiServiceSettings
from plugins.ai.service.ai_agent_client import (
    AiAgentClient,
    platform_identity,
    user_identity,
)


def _settings(token: str = 'internal-token') -> AiServiceSettings:
    return AiServiceSettings(
        base_url='http://sidecar.test',
        internal_token=token,
        platform_owner_id='ruoyi:platform',
        connect_timeout=2,
        request_timeout=5,
    )


def test_identity_helpers() -> None:
    """用户身份与平台身份使用固定前缀。"""
    assert user_identity(7) == 'ruoyi:u7'
    assert platform_identity(_settings()) == 'ruoyi:platform'


@pytest.mark.asyncio
async def test_request_sends_internal_headers_and_never_forwarded_token() -> None:
    """客户端应只发送内部令牌与用户身份，不携带浏览器凭据。"""
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured['method'] = request.method
        captured['path'] = request.url.path
        captured['headers'] = dict(request.headers)
        captured['body'] = json.loads(request.content)
        return httpx.Response(200, json={'ok': True})

    client = AiAgentClient(settings=_settings(), transport=httpx.MockTransport(handler))
    result = await client.request(
        'POST',
        '/sessions/',
        user_id='ruoyi:u9',
        json={'agent_id': 'agent-1'},
    )

    assert result == {'ok': True}
    assert captured['method'] == 'POST'
    assert captured['path'] == '/sessions/'
    assert captured['headers']['x-internal-token'] == 'internal-token'
    assert captured['headers']['x-user-id'] == 'ruoyi:u9'
    assert 'authorization' not in captured['headers']
    assert captured['body'] == {'agent_id': 'agent-1'}


@pytest.mark.asyncio
async def test_request_requires_internal_token() -> None:
    """未配置内部令牌时返回 503，而不是向侧车发出匿名请求。"""

    def handler(_: httpx.Request) -> httpx.Response:  # pragma: no cover - should not run
        raise AssertionError('request should not be sent')

    client = AiAgentClient(settings=_settings(token=''), transport=httpx.MockTransport(handler))

    with pytest.raises(HTTPException) as exc_info:
        await client.request('GET', '/health', user_id='ruoyi:platform')

    assert exc_info.value.status_code == HTTPStatus.SERVICE_UNAVAILABLE


@pytest.mark.asyncio
async def test_upstream_404_is_preserved() -> None:
    """会话不存在时保留 404，供上层重建 Agent。"""

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={'detail': 'session missing'})

    client = AiAgentClient(settings=_settings(), transport=httpx.MockTransport(handler))

    with pytest.raises(HTTPException) as exc_info:
        await client.request('GET', '/sessions/x', user_id='ruoyi:u1')

    assert exc_info.value.status_code == HTTPStatus.NOT_FOUND
    assert 'session missing' in str(exc_info.value.detail)


@pytest.mark.asyncio
async def test_upstream_auth_and_server_errors_become_503() -> None:
    """侧车鉴权或内部错误对浏览器统一表现为服务不可用，避免泄露内部配置。"""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == '/credential/':
            return httpx.Response(401, json={'detail': 'bad token'})
        return httpx.Response(500, json={'detail': 'boom'})

    client = AiAgentClient(settings=_settings(), transport=httpx.MockTransport(handler))

    for path in ('/credential/', '/chat/'):
        with pytest.raises(HTTPException) as exc_info:
            await client.request('POST', path, user_id='ruoyi:platform', json={})
        assert exc_info.value.status_code == HTTPStatus.SERVICE_UNAVAILABLE


@pytest.mark.asyncio
async def test_upstream_403_preserves_policy_message() -> None:
    """403 安全策略拒绝应保留可读细节，避免被当成令牌失效。"""

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={'detail': "Stdio MCP command 'npx' is not in this service's allowed stdio commands."})

    client = AiAgentClient(settings=_settings(), transport=httpx.MockTransport(handler))

    with pytest.raises(HTTPException) as exc_info:
        await client.request('POST', '/workspace/mcp', user_id='ruoyi:u1', json={})

    assert exc_info.value.status_code == HTTPStatus.FORBIDDEN
    assert 'allowed stdio commands' in str(exc_info.value.detail)


@pytest.mark.asyncio
async def test_upstream_validation_error_returns_readable_message() -> None:
    """422 参数错误映射为可读提示，并保留简洁字符串细节。"""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == '/workspace/skill/upload':
            return httpx.Response(422, json={'detail': 'No SKILL.md found in uploaded folder'})
        return httpx.Response(422, json={'detail': [{'msg': 'invalid'}]})

    client = AiAgentClient(settings=_settings(), transport=httpx.MockTransport(handler))

    with pytest.raises(HTTPException) as exc_info:
        await client.request('POST', '/sessions/', user_id='ruoyi:u1', json={})

    assert exc_info.value.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert '参数' in str(exc_info.value.detail)

    with pytest.raises(HTTPException) as upload_exc:
        await client.request('POST', '/workspace/skill/upload', user_id='ruoyi:u1', json={})

    assert upload_exc.value.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert 'No SKILL.md' in str(upload_exc.value.detail)


@pytest.mark.asyncio
async def test_request_multipart_omits_json_content_type_and_handles_empty_201() -> None:
    """multipart 上传应使用 httpx 自动边界而非强制 application/json。"""
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured['headers'] = dict(request.headers)
        captured['body'] = request.content
        return httpx.Response(201, content=b'')

    client = AiAgentClient(settings=_settings(), transport=httpx.MockTransport(handler))
    result = await client.request_multipart(
        'POST',
        '/workspace/skill/upload',
        user_id='ruoyi:u2',
        params={'agent_id': 'a1', 'session_id': 's1'},
        data={'manifest': '{"entries":[]}'},
        files=[('files', ('demo/SKILL.md', b'# Demo', 'text/markdown'))],
    )

    assert result is None
    assert captured['headers']['x-internal-token'] == 'internal-token'
    assert captured['headers']['x-user-id'] == 'ruoyi:u2'
    assert captured['headers']['content-type'].startswith('multipart/form-data; boundary=')
    assert b'demo/SKILL.md' in captured['body']


@pytest.mark.asyncio
async def test_open_stream_sends_sse_headers_and_returns_body() -> None:
    """SSE 连接应使用 text/event-stream 与 after 游标。"""
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured['headers'] = dict(request.headers)
        captured['params'] = dict(request.url.params)
        return httpx.Response(
            200,
            headers={'content-type': 'text/event-stream'},
            content=b'data: {"type":"REPLY_START"}\n\n',
        )

    client = AiAgentClient(settings=_settings(), transport=httpx.MockTransport(handler))
    http_client, response = await client.open_stream(
        user_id='ruoyi:u3',
        session_id='s1',
        agent_id='a1',
        after='407-0',
    )
    try:
        assert captured['headers']['accept'] == 'text/event-stream'
        assert captured['headers']['x-internal-token'] == 'internal-token'
        assert captured['headers']['x-user-id'] == 'ruoyi:u3'
        assert captured['params'] == {'agent_id': 'a1', 'after': '407-0'}
        assert response.status_code == HTTPStatus.OK
        assert b'REPLY_START' in await response.aread()
    finally:
        await response.aclose()
        await http_client.aclose()


@pytest.mark.asyncio
async def test_open_stream_non_200_raises_and_closes() -> None:
    """SSE 建连失败时应读取错误并关闭上游连接。"""

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={'detail': 'agent not found'})

    client = AiAgentClient(settings=_settings(), transport=httpx.MockTransport(handler))

    with pytest.raises(HTTPException) as exc_info:
        await client.open_stream(user_id='ruoyi:u1', session_id='s1', agent_id='missing')

    assert exc_info.value.status_code == HTTPStatus.NOT_FOUND
    assert 'agent not found' in str(exc_info.value.detail)
