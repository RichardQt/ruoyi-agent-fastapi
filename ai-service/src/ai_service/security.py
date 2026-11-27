# -*- coding: utf-8 -*-
"""ASGI middleware enforcing the internal service token."""
import hmac

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

PUBLIC_PATHS = frozenset({'/healthz'})


class InternalTokenMiddleware:
    """Require ``X-Internal-Token`` on every request except the health probe."""

    def __init__(self, app: ASGIApp, token: str) -> None:
        self.app = app
        self._token = token

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope['type'] == 'websocket':
            await send({'type': 'websocket.close', 'code': 1008})
            return
        if scope['type'] != 'http':
            await self.app(scope, receive, send)
            return
        if scope.get('path') in PUBLIC_PATHS:
            await self.app(scope, receive, send)
            return
        provided = Headers(scope=scope).get('x-internal-token', '')
        if not hmac.compare_digest(provided, self._token):
            response = JSONResponse({'detail': 'unauthorized'}, status_code=401)
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)
