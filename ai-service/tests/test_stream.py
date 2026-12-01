# -*- coding: utf-8 -*-
"""Tests for the sidecar streaming chat completion endpoint."""
import json
from collections.abc import AsyncGenerator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from agentscope.app.deps import get_current_user_id, get_resource_access_service
from agentscope.message import TextBlock, ThinkingBlock
from agentscope.model import ChatModelBase, ChatResponse
from agentscope.model._model_usage import ChatUsage
from ai_service import stream as stream_module


class _FakeStreamingModel(ChatModelBase):
    def __init__(self) -> None:
        # Bypass credential/parameter setup for unit test
        self.model = 'fake-model'
        self.stream = True
        self.max_retries = 0
        self.retry_delay = 0.0

    async def __call__(self, messages, tools=None, tool_choice=None, **kwargs):
        async def _gen() -> AsyncGenerator[ChatResponse, None]:
            yield ChatResponse(content=[ThinkingBlock(thinking='先核对引用[1]')], is_last=False)
            yield ChatResponse(content=[TextBlock(text='答案是')], is_last=False)
            yield ChatResponse(content=[TextBlock(text='自凝胶止血粉[1]。')], is_last=False)
            yield ChatResponse(
                content=[
                    ThinkingBlock(thinking='先核对引用[1]'),
                    TextBlock(text='答案是自凝胶止血粉[1]。'),
                ],
                is_last=True,
                usage=ChatUsage(input_tokens=42, output_tokens=12, time=0.5),
            )

        return _gen()


def test_stream_model_emits_thinking_deltas_and_done(monkeypatch: pytest.MonkeyPatch) -> None:
    app = FastAPI()
    app.include_router(stream_module.stream_router)
    app.dependency_overrides[get_current_user_id] = lambda: 'ruoyi:u1'
    app.dependency_overrides[get_resource_access_service] = lambda: object()

    async def _fake_build_model(*args, **kwargs):
        return _FakeStreamingModel()

    monkeypatch.setattr(stream_module, 'build_chat_model', _fake_build_model)

    client = TestClient(app)
    with client.stream(
        'POST',
        '/model/stream/',
        json={
            'credential_id': 'cred-1',
            'model': 'fake-model',
            'messages': [{'role': 'user', 'content': '测试'}],
        },
    ) as response:
        assert response.status_code == 200
        raw_text = ''.join(response.iter_text())

    events = []
    cur_event = None
    for line in raw_text.splitlines():
        if line.startswith('event:'):
            cur_event = line.split(':', 1)[1].strip()
        elif line.startswith('data:'):
            events.append((cur_event, json.loads(line.split(':', 1)[1].strip())))

    assert [e for e, _ in events] == ['thinking', 'delta', 'delta', 'done']
    assert events[0][1]['delta'] == '先核对引用[1]'
    assert ''.join(p['delta'] for e, p in events if e == 'delta') == '答案是自凝胶止血粉[1]。'
    assert events[-1][1]['usage']['input_tokens'] == 42
    assert events[-1][1]['usage']['output_tokens'] == 12
