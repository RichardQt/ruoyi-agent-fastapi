# -*- coding: utf-8 -*-
"""Model connectivity probe endpoint for the sidecar.

Mounted as an extra route in ``build_app``. It resolves a stored
credential, builds the chat model exactly the way a session would, and
issues a one-token completion so a misconfigured API key, Base URL or
model code fails here instead of during a real conversation.
"""
import asyncio
import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from agentscope.app._service import get_model as build_chat_model
from agentscope.app._service import ResourceAccessService
from agentscope.app.deps import get_current_user_id, get_resource_access_service
from agentscope.app.storage import ChatModelConfig
from agentscope.message import Msg
from agentscope.model import ChatModelBase, ChatResponse

MAX_PROBE_TIMEOUT = 60.0

probe_router = APIRouter(prefix='/model', tags=['model'])


class ProbeRequest(BaseModel):
    """Minimal description of the model to probe."""

    credential_id: str = Field(description='stored credential id')
    model: str = Field(description='model code to call')
    model_class: str = Field(default='', description='optional model class type')
    max_tokens: int = Field(default=1, ge=1, le=64, description='completion budget for the probe')
    parameters: dict[str, Any] = Field(default_factory=dict, description='optional model parameters to validate')
    timeout: float = Field(default=30.0, gt=0, le=MAX_PROBE_TIMEOUT, description='seconds to wait')


class ProbeResponse(BaseModel):
    """Outcome of the probe."""

    ok: bool = Field(description='whether the provider answered successfully')
    reply: str = Field(default='', description='trimmed reply text, for display only')
    usage: dict[str, Any] | None = Field(default=None, description='token usage when reported')
    elapsed_ms: int = Field(default=0, description='wall-clock duration of the call')


@probe_router.post(
    '/probe/',
    response_model=ProbeResponse,
    summary='Probe a stored chat model with a one-token completion',
)
async def probe_model(
    body: ProbeRequest,
    user_id: str = Depends(get_current_user_id),
    access: ResourceAccessService = Depends(get_resource_access_service),
) -> ProbeResponse:
    """Build the model from its credential and send a minimal ping."""
    started = time.perf_counter()
    try:
        probe_params = {k: v for k, v in (body.parameters or {}).items() if v is not None}
        probe_params['max_tokens'] = body.max_tokens
        model_instance = await build_chat_model(
            user_id,
            ChatModelConfig(
                type='probe',
                credential_id=body.credential_id,
                model=body.model,
                model_class=body.model_class,
                parameters=probe_params,
            ),
            access,
        )
        if not isinstance(model_instance, ChatModelBase):
            raise HTTPException(
                status_code=422,
                detail=f'Credential does not provide a chat model: {body.credential_id}',
            )

        ping = Msg(name='probe', role='user', content=[{'type': 'text', 'text': 'ping'}])
        outcome = await asyncio.wait_for(model_instance([ping]), timeout=body.timeout)
        # 非流式模型直接返回 ChatResponse；流式模型返回 async generator，
        # 需要逐块消费并在 is_last 的块上取 usage。
        if isinstance(outcome, ChatResponse):
            response = outcome
        else:
            response = None
            usage = None
            async for chunk in outcome:
                response = chunk
                if getattr(chunk, 'is_last', False):
                    break
            if response is None:
                raise HTTPException(status_code=502, detail='Model returned no response chunks')
    except asyncio.TimeoutError as exc:
        raise HTTPException(status_code=504, detail=f'Model did not answer within {body.timeout:.0f}s') from exc
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001 - provider errors are surfaced to the BFF
        raise HTTPException(status_code=502, detail=f'{type(exc).__name__}: {exc!s}'[:400]) from exc

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    usage = None
    if getattr(response, 'usage', None) is not None:
        usage_model = response.usage
        usage = {
            'input_tokens': getattr(usage_model, 'input_tokens', None),
            'output_tokens': getattr(usage_model, 'output_tokens', None),
            'total_tokens': getattr(usage_model, 'total_tokens', None),
        }
    text_blocks = [block for block in (response.content or []) if getattr(block, 'type', '') == 'text']
    reply = ''.join(getattr(block, 'text', '') for block in text_blocks).strip()

    return ProbeResponse(ok=True, reply=reply[:500], usage=usage, elapsed_ms=elapsed_ms)
