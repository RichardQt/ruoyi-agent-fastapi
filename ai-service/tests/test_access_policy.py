# -*- coding: utf-8 -*-
"""Shared-resource policy tests."""
import pytest
from agentscope.app.access import ResourceKind

from ai_service.access_policy import PlatformSharedResourcePolicy


class _Record:
    def __init__(self, record_id: str) -> None:
        self.id = record_id


class _FakeStorage:
    async def list_credentials(self, user_id: str) -> list[_Record]:
        return [_Record('cred-1')] if user_id == 'ruoyi:platform' else []

    async def list_knowledge_bases(self, user_id: str) -> list[_Record]:
        return [_Record('kb-1')] if user_id == 'ruoyi:platform' else []


@pytest.mark.asyncio
async def test_platform_resources_are_shared_read_only() -> None:
    policy = PlatformSharedResourcePolicy('ruoyi:platform')
    storage = _FakeStorage()

    credentials = await policy.list_accessible('ruoyi:u1', ResourceKind.CREDENTIAL, storage)
    assert [(ref.owner_id, ref.resource_id, ref.permission.value) for ref in credentials] == [
        ('ruoyi:platform', 'cred-1', 'read'),
    ]
    knowledge_bases = await policy.list_accessible('ruoyi:u1', ResourceKind.KNOWLEDGE_BASE, storage)
    assert [(ref.owner_id, ref.resource_id, ref.permission.value) for ref in knowledge_bases] == [
        ('ruoyi:platform', 'kb-1', 'read'),
    ]
    assert await policy.list_accessible('ruoyi:u1', ResourceKind.AGENT, storage) == []
    assert await policy.list_accessible('ruoyi:platform', ResourceKind.CREDENTIAL, storage) == []
