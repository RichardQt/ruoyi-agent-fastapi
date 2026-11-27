"""Offline tests for the fake OpenAI-compatible server used in smoke runs."""
import json

from fastapi.testclient import TestClient

from fake_openai_server import app


def _sse_payloads(lines):
    payloads = []
    for line in lines:
        if not line.startswith('data:'):
            continue
        raw = line[5:].strip()
        if raw == '[DONE]':
            continue
        payloads.append(json.loads(raw))
    return payloads


def test_fake_server_streams_text() -> None:
    """默认对话返回逐字文本、结束原因和 usage。"""
    client = TestClient(app)
    with client.stream(
        'POST',
        '/v1/chat/completions',
        json={
            'model': 'fake-chat',
            'stream': True,
            'messages': [{'role': 'user', 'content': '你好'}],
        },
    ) as response:
        assert response.status_code == 200
        assert response.headers['content-type'].startswith('text/event-stream')
        payloads = _sse_payloads(response.iter_lines())

    text = ''.join(
        choice.get('delta', {}).get('content', '')
        for payload in payloads
        for choice in payload.get('choices', [])
    )
    assert '你好' in text
    assert payloads[-1]['choices'][0]['finish_reason'] == 'stop'
    assert payloads[-1]['usage']['total_tokens'] > 0


def test_fake_server_emits_tool_call_when_asked() -> None:
    """use-tool 会触发 get_current_time 工具调用，供 HITL/工具卡冒烟使用。"""
    client = TestClient(app)
    with client.stream(
        'POST',
        '/v1/chat/completions',
        json={
            'model': 'fake-chat',
            'stream': True,
            'messages': [{'role': 'user', 'content': 'use-tool 查时间'}],
            'tools': [
                {
                    'type': 'function',
                    'function': {
                        'name': 'get_current_time',
                        'description': 'current time',
                        'parameters': {'type': 'object', 'properties': {}},
                    },
                },
            ],
        },
    ) as response:
        payloads = _sse_payloads(response.iter_lines())

    tool_calls = [
        tool_call
        for payload in payloads
        for choice in payload.get('choices', [])
        for tool_call in choice.get('delta', {}).get('tool_calls', [])
    ]
    assert tool_calls
    assert tool_calls[0]['function']['name'] == 'get_current_time'
    assert payloads[-1]['choices'][0]['finish_reason'] == 'tool_calls'


def test_fake_server_answers_tool_result() -> None:
    """工具结果回传后返回最终文本。"""
    client = TestClient(app)
    with client.stream(
        'POST',
        '/v1/chat/completions',
        json={
            'model': 'fake-chat',
            'stream': True,
            'messages': [
                {'role': 'user', 'content': 'use-tool 查时间'},
                {'role': 'tool', 'content': '2026-01-01T00:00:00Z'},
            ],
        },
    ) as response:
        payloads = _sse_payloads(response.iter_lines())

    text = ''.join(
        choice.get('delta', {}).get('content', '')
        for payload in payloads
        for choice in payload.get('choices', [])
    )
    assert '2026-01-01T00:00:00Z' in text
    assert payloads[-1]['choices'][0]['finish_reason'] == 'stop'
