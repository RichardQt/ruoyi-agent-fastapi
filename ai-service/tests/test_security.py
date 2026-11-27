# -*- coding: utf-8 -*-
"""Internal token middleware tests."""
import httpx
import pytest
from fastapi import FastAPI

from ai_service.security import InternalTokenMiddleware


@pytest.mark.asyncio
async def test_healthz_is_public_and_other_routes_require_token() -> None:
    app = FastAPI()
    app.add_middleware(InternalTokenMiddleware, token='secret')

    @app.get('/healthz')
    async def healthz() -> dict[str, str]:
        return {'status': 'ok'}

    @app.get('/protected')
    async def protected() -> dict[str, bool]:
        return {'ok': True}

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url='http://test') as client:
        assert (await client.get('/healthz')).status_code == 200
        assert (await client.get('/protected')).status_code == 401
        assert (await client.get('/protected', headers={'X-Internal-Token': 'wrong'})).status_code == 401
        allowed = await client.get('/protected', headers={'X-Internal-Token': 'secret'})
        assert allowed.status_code == 200
        assert allowed.json() == {'ok': True}
