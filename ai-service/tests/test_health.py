# -*- coding: utf-8 -*-
"""Sidecar health and auth smoke tests."""
from pathlib import Path

import httpx
import pytest

from ai_service.app import build_app
from ai_service.config import Settings


@pytest.mark.asyncio
async def test_healthz_is_public(tmp_path: Path) -> None:
    settings = Settings(
        internal_token='test-token',
        storage_url=f'sqlite+aiosqlite:///{(tmp_path / "agentscope.db").as_posix()}',
        qdrant_mode='path',
        qdrant_path=str(tmp_path / 'qdrant'),
        workspace_dir=str(tmp_path / 'workspaces'),
        blob_dir=str(tmp_path / 'blobs'),
        message_bus='memory',
        enable_index_worker=False,
        enable_scheduler=False,
    )
    app = build_app(settings)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url='http://test') as client:
        health = await client.get('/healthz')
        assert health.status_code == 200
        assert health.json() == {'status': 'ok'}

        unauthorized = await client.get('/agent/')
        assert unauthorized.status_code == 401
