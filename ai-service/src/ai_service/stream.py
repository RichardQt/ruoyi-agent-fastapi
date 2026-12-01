# -*- coding: utf-8 -*-
"""Streaming chat-model completion endpoint for the sidecar.

Used by RuoYi BFF features such as Knowledge Base Chat so they can stream
answers from any model provider configured in RuoYi Model Management
(OpenAI, OpenAIResponses, Anthropic, DashScope, DeepSeek, Google, Ollama, ...)
through AgentScope's unified credential and model adapters.
"""
import asyncio
import json
import time
from collections.abc import AsyncGenerator
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from agentscope.app._service import ResourceAccessService
from agentscope.app._service import get_model as build_chat_model
from agentscope.app.deps import get_current_user_id, get_resource_access_service
from agentscope.app.storage import ChatModelConfig
from agentscope.message import Msg, TextBlock, ThinkingBlock
from agentscope.model import ChatModelBase, ChatResponse

MAX_STREAM_TIMEOUT = 300.0

stream_router = APIRouter(prefix='/model', tags=['model'])


class StreamChatMessage(BaseModel):
    """One chat message passed to the model."""

    role: Literal['system', 'user', 'assistant']
    content: str = Field(min_length=1)


class ModelStreamRequest(BaseModel):
    """Streaming completion request referencing a synced AgentScope credential."""

    credential_id: str = Field(description='stored credential id')
    model: str = Field(description='model code to call')
    model_class: str = Field(default='', description='optional model class type')
    messages: list[StreamChatMessage] = Field(min_length=1, description='conversation messages')
    parameters: dict[str, Any] = Field(default_factory=dict, description='optional model parameters')
    timeout: float = Field(default=120.0, gt=0, le=MAX_STREAM_TIMEOUT, description='overall stream timeout in seconds')


def _sse_frame(event: str, payload: dict[str, Any]) -> bytes:
    body = json.dumps(payload, ensure_ascii=False)
    return f'event: {event}\ndata: {body}\n\n'.encode('utf-8')


def _extract_usage(response: ChatResponse | None) -> dict[str, Any] | None:
    usage_model = getattr(response, 'usage', None)
    if usage_model is None:
        return None
    input_tokens = getattr(usage_model, 'input_tokens', None)
    output_tokens = getattr(usage_model, 'output_tokens', None)
    total_tokens = getattr(usage_model, 'total_tokens', None)
    if total_tokens is None and isinstance(input_tokens, int) and isinstance(output_tokens, int):
        total_tokens = input_tokens + output_tokens
    return {
        'input_tokens': input_tokens,
        'output_tokens': output_tokens,
        'total_tokens': total_tokens,
    }


def _extract_text_and_thinking(response: ChatResponse) -> tuple[str, str]:
    texts: list[str] = []
    thinkings: list[str] = []
    for block in response.content or []:
        block_type = getattr(block, 'type', '')
        if isinstance(block, TextBlock) or block_type == 'text':
            text = getattr(block, 'text', '')
            if text:
                texts.append(text)
        elif isinstance(block, ThinkingBlock) or block_type == 'thinking':
            thinking = getattr(block, 'thinking', '')
            if thinking:
                thinkings.append(thinking)
    return ''.join(texts), ''.join(thinkings)


@stream_router.post(
    '/stream/',
    summary='Stream a chat model completion via SSE using a stored credential',
)
async def stream_model(
    body: ModelStreamRequest,
    user_id: str = Depends(get_current_user_id),
    access: ResourceAccessService = Depends(get_resource_access_service),
) -> StreamingResponse:
    """Resolve the credential, invoke the model in streaming mode, and emit SSE frames."""
    clean_params = {k: v for k, v in (body.parameters or {}).items() if v is not None}
    try:
        model_instance = await build_chat_model(
            user_id,
            ChatModelConfig(
                type='stream',
                credential_id=body.credential_id,
                model=body.model,
                model_class=body.model_class,
                parameters=clean_params,
            ),
            access,
        )
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f'{type(exc).__name__}: {exc!s}'[:400]) from exc

    if not isinstance(model_instance, ChatModelBase):
        raise HTTPException(
            status_code=422,
            detail=f'Credential does not provide a chat model: {body.credential_id}',
        )

    as_messages = [
        Msg(
            name=item.role,
            role=item.role,
            content=[{'type': 'text', 'text': item.content}],
        )
        for item in body.messages
    ]

    async def generate() -> AsyncGenerator[bytes, None]:
        started = time.perf_counter()
        emitted_text = ''
        emitted_thinking = ''
        last_response: ChatResponse | None = None
        try:
            yield b': connected\n\n'
            outcome = await asyncio.wait_for(model_instance(as_messages), timeout=body.timeout)
            if isinstance(outcome, ChatResponse):
                last_response = outcome
                text, thinking = _extract_text_and_thinking(outcome)
                if thinking:
                    emitted_thinking += thinking
                    yield _sse_frame('thinking', {'delta': thinking})
                if text:
                    emitted_text += text
                    yield _sse_frame('delta', {'delta': text})
            else:
                async for chunk in outcome:
                    last_response = chunk
                    text, thinking = _extract_text_and_thinking(chunk)
                    if getattr(chunk, 'is_last', False):
                        # Final chunk carries accumulated full content; emit any suffix not already streamed.
                        if thinking and not emitted_thinking:
                            emitted_thinking = thinking
                            yield _sse_frame('thinking', {'delta': thinking})
                        elif thinking and len(thinking) > len(emitted_thinking) and thinking.startswith(emitted_thinking):
                            suffix = thinking[len(emitted_thinking) :]
                            emitted_thinking = thinking
                            if suffix:
                                yield _sse_frame('thinking', {'delta': suffix})

                        if text and not emitted_text:
                            emitted_text = text
                            yield _sse_frame('delta', {'delta': text})
                        elif text and len(text) > len(emitted_text) and text.startswith(emitted_text):
                            suffix = text[len(emitted_text) :]
                            emitted_text = text
                            if suffix:
                                yield _sse_frame('delta', {'delta': suffix})
                        break

                    if thinking:
                        emitted_thinking += thinking
                        yield _sse_frame('thinking', {'delta': thinking})
                    if text:
                        emitted_text += text
                        yield _sse_frame('delta', {'delta': text})

            elapsed_ms = int((time.perf_counter() - started) * 1000)
            yield _sse_frame(
                'done',
                {
                    'usage': _extract_usage(last_response),
                    'elapsed_ms': elapsed_ms,
                },
            )
        except asyncio.CancelledError:
            raise
        except asyncio.TimeoutError:
            yield _sse_frame('error', {'message': f'模型响应超时（>{body.timeout:.0f}s）'})
        except Exception as exc:  # noqa: BLE001
            yield _sse_frame('error', {'message': f'{type(exc).__name__}: {exc!s}'[:400]})

    return StreamingResponse(
        generate(),
        media_type='text/event-stream',
        headers={
            'Cache-Control': 'no-cache, no-transform',
            'Connection': 'keep-alive',
            'X-Accel-Buffering': 'no',
        },
    )
