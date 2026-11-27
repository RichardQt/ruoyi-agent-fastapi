"""A minimal OpenAI-compatible chat server used for offline smoke tests.

Run standalone::

    python tests/fake_openai_server.py --port 9101

Behaviour:
- ``/v1/models`` lists a single ``fake-chat`` model.
- ``/v1/chat/completions`` streams a short Chinese answer character by character.
- If the latest user text contains ``use-tool`` and the request advertises tools,
  the first response calls the ``get_current_time`` tool; the follow-up request
  (which contains a tool message) answers with the tool result.
"""
import argparse
import asyncio
import json
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

MODEL = 'fake-chat'
app = FastAPI(title='Fake OpenAI Server')


def _chunk(delta: dict, finish_reason: str | None = None, usage: dict | None = None) -> dict:
    payload = {
        'id': f'chatcmpl-{uuid.uuid4().hex[:12]}',
        'object': 'chat.completion.chunk',
        'created': int(time.time()),
        'model': MODEL,
        'choices': [{'index': 0, 'delta': delta, 'finish_reason': finish_reason}],
    }
    if usage is not None:
        payload['usage'] = usage
    return payload


def _latest_user_text(messages: list[dict]) -> str:
    texts = []
    for message in messages:
        if message.get('role') == 'user':
            content = message.get('content')
            if isinstance(content, str):
                texts.append(content)
            elif isinstance(content, list):
                texts.extend(part.get('text', '') for part in content if isinstance(part, dict))
    return '\n'.join(texts)


def _tool_result_text(messages: list[dict]) -> str | None:
    for message in reversed(messages):
        if message.get('role') == 'tool':
            return str(message.get('content'))[:500]
    return None


def _sse(payload: dict) -> bytes:
    return f'data: {json.dumps(payload, ensure_ascii=False)}\n\n'.encode()


async def _stream_chat(payload: dict) -> StreamingResponse:
    messages = payload.get('messages') or []
    tools = payload.get('tools') or []
    latest = _latest_user_text(messages)
    tool_result = _tool_result_text(messages)
    tool_names = {
        (tool.get('function') or {}).get('name')
        for tool in tools
        if isinstance(tool, dict)
    }

    async def generate():
        yield _sse(_chunk({'role': 'assistant', 'content': ''}))
        if 'use-tool' in latest and not tool_result and 'get_current_time' in tool_names:
            call_id = f'call_{uuid.uuid4().hex[:8]}'
            yield _sse(
                _chunk(
                    {
                        'tool_calls': [
                            {
                                'index': 0,
                                'id': call_id,
                                'type': 'function',
                                'function': {'name': 'get_current_time', 'arguments': ''},
                            },
                        ],
                    },
                ),
            )
            await asyncio.sleep(0.02)
            yield _sse(
                _chunk(
                    {
                        'tool_calls': [
                            {'index': 0, 'function': {'arguments': '{}'}},
                        ],
                    },
                ),
            )
            await asyncio.sleep(0.02)
            yield _sse(_chunk({}, finish_reason='tool_calls'))
            yield b'data: [DONE]\n\n'
            return

        slow = 'slow' in latest
        if tool_result is not None:
            answer = f'工具返回：{tool_result}'
        else:
            answer = f'你好，我是测试模型。收到你的消息：{latest[-80:]}'
        if slow:
            answer = ('这是一段用于测试停止功能的较长回复。' * 8)[:200]
        for char in answer:
            yield _sse(_chunk({'content': char}))
            await asyncio.sleep(0.15 if slow else 0.01)
        yield _sse(
            _chunk(
                {},
                finish_reason='stop',
                usage={'prompt_tokens': 12, 'completion_tokens': len(answer), 'total_tokens': 12 + len(answer)},
            ),
        )
        yield b'data: [DONE]\n\n'

    return StreamingResponse(generate(), media_type='text/event-stream')


@app.get('/v1/models')
async def list_models() -> dict:
    """Return the fake model catalogue."""
    return {'object': 'list', 'data': [{'id': MODEL, 'object': 'model', 'owned_by': 'fake'}]}


@app.post('/v1/chat/completions')
async def chat_completions(request: Request):
    """Answer non-streaming JSON and streaming SSE requests."""
    payload = await request.json()
    if payload.get('stream'):
        return await _stream_chat(payload)
    messages = payload.get('messages') or []
    answer = f'你好，我是测试模型。收到你的消息：{_latest_user_text(messages)[:80]}'
    return {
        'id': f'chatcmpl-{uuid.uuid4().hex[:12]}',
        'object': 'chat.completion',
        'created': int(time.time()),
        'model': MODEL,
        'choices': [
            {
                'index': 0,
                'message': {'role': 'assistant', 'content': answer},
                'finish_reason': 'stop',
            },
        ],
        'usage': {'prompt_tokens': 12, 'completion_tokens': len(answer), 'total_tokens': 12 + len(answer)},
    }


def main() -> None:
    """Run the fake server with uvicorn."""
    import uvicorn

    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=9101)
    args = parser.parse_args()
    uvicorn.run(app, host=args.host, port=args.port, log_level='warning')


if __name__ == '__main__':
    main()
