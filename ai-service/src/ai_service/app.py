# -*- coding: utf-8 -*-
"""Build the AgentScope FastAPI application."""
import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware import Middleware

from agentscope.app import create_app
from agentscope.app.hub import ClawSkillHub, GitHubMCPHub
from agentscope.app.message_bus import InMemoryMessageBus
from agentscope.app.rag.blob_store import LocalBlobStore
from agentscope.app.rag.knowledge_base_manager import CollectionPerKbManager
from agentscope.app.storage import AsyncSQLAlchemyStorage
from agentscope.app.workspace_manager import LocalWorkspaceManager
from agentscope.rag import ApproxTokenChunker, QdrantStore

from .access_policy import PlatformSharedResourcePolicy
from .config import Settings, get_settings
from .probe import probe_router
from .safety import read_only_tools, safe_agent_middlewares
from .security import InternalTokenMiddleware
from .stream import stream_router


def _build_message_bus(settings: Settings):
    """Build the in-process bus or a Redis-backed bus for multi-worker use."""
    if settings.message_bus == 'memory':
        return InMemoryMessageBus()
    from agentscope.app.message_bus import RedisMessageBus

    return RedisMessageBus(
        host=settings.redis_host,
        port=settings.redis_port,
        db=settings.redis_db,
        password=settings.redis_password or None,
    )


def build_app(settings: Settings | None = None) -> FastAPI:
    """Assemble the AgentScope sidecar application."""
    settings = settings or get_settings()
    logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))

    directories = [settings.workspace_dir, settings.blob_dir]
    if settings.qdrant_mode == 'path':
        directories.append(settings.qdrant_path)
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)

    storage = AsyncSQLAlchemyStorage(settings.storage_url, create_tables=True)
    vector_store = (
        QdrantStore(path=settings.qdrant_path)
        if settings.qdrant_mode == 'path'
        else QdrantStore(url=settings.qdrant_url, api_key=settings.qdrant_api_key or None)
    )

    app = create_app(
        storage=storage,
        message_bus=_build_message_bus(settings),
        workspace_manager=LocalWorkspaceManager(
            basedir=settings.workspace_dir,
            default_mcps=[],
            ttl=3600,
        ),
        knowledge_base_manager=CollectionPerKbManager(storage=storage, vector_store=vector_store),
        knowledge_chunkers=[ApproxTokenChunker],
        blob_store=LocalBlobStore(settings.blob_dir),
        enable_index_worker=settings.enable_index_worker,
        mcp_hubs=[GitHubMCPHub()] if settings.enable_public_hubs else [],
        skill_hubs=[ClawSkillHub()] if settings.enable_public_hubs else [],
        resource_access_policy=PlatformSharedResourcePolicy(settings.platform_owner_id),
        extra_middlewares=[
            Middleware(
                InternalTokenMiddleware,
                token=settings.internal_token.get_secret_value(),
            ),
        ],
        extra_agent_middlewares=safe_agent_middlewares,
        extra_agent_tools=read_only_tools,
        allowed_stdio_commands=settings.allowed_stdio_commands,
        enable_channel_worker=False,
        enable_scheduler=settings.enable_scheduler,
        title='RuoYi AgentScope Service',
    )

    @app.get('/healthz', include_in_schema=False)
    async def healthz() -> dict[str, str]:
        return {'status': 'ok'}

    # 模型连通性探测与流式补全：与聊天共用同一凭证解析路径（见 probe.py / stream.py）。
    app.include_router(probe_router)
    app.include_router(stream_router)

    return app
