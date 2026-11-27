# -*- coding: utf-8 -*-
"""Tool safety middleware tests."""
from types import SimpleNamespace

import pytest

from agentscope.permission import PermissionBehavior, PermissionDecision
from ai_service.safety import SafeToolMiddleware


@pytest.mark.asyncio
async def test_safe_tool_middleware_allows_skill_and_read_only_tools() -> None:
    mw = SafeToolMiddleware()

    async def unreachable_next(**_kwargs):  # pragma: no cover
        raise AssertionError('next_handler should not be called for allowlisted tools')

    for name in ('Read', 'Glob', 'Grep', 'Skill', 'get_current_time'):
        decision = await mw.on_check_permission(
            None,
            {'tool_call': SimpleNamespace(name=name), 'tool': None},
            unreachable_next,
        )
        assert decision.behavior == PermissionBehavior.ALLOW


@pytest.mark.asyncio
async def test_safe_tool_middleware_denies_dangerous_builtins() -> None:
    mw = SafeToolMiddleware()

    async def unreachable_next(**_kwargs):  # pragma: no cover
        raise AssertionError('next_handler should not be called for denied tools')

    for name in ('Bash', 'PowerShell', 'Write', 'Edit', 'ResetTools', 'reset_tools'):
        decision = await mw.on_check_permission(
            None,
            {'tool_call': SimpleNamespace(name=name), 'tool': SimpleNamespace(is_mcp=True)},
            unreachable_next,
        )
        assert decision.behavior == PermissionBehavior.DENY


@pytest.mark.asyncio
async def test_safe_tool_middleware_delegates_mcp_tools() -> None:
    mw = SafeToolMiddleware()
    called = False

    async def next_handler(**_kwargs):
        nonlocal called
        called = True
        return PermissionDecision(behavior=PermissionBehavior.ASK, message='Confirm MCP tool')

    decision = await mw.on_check_permission(
        None,
        {
            'tool_call': SimpleNamespace(name='mcp__docs__search'),
            'tool': SimpleNamespace(is_mcp=True),
        },
        next_handler,
    )
    assert called is True
    assert decision.behavior == PermissionBehavior.ASK


@pytest.mark.asyncio
async def test_safe_tool_middleware_denies_unlisted_tools_even_when_next_allows() -> None:
    mw = SafeToolMiddleware()

    async def allow_next(**_kwargs):  # pragma: no cover
        return PermissionDecision(behavior=PermissionBehavior.ALLOW, message='bypassed')

    for name in ('Bash', 'Write', 'Edit', 'reset_tools', 'WebSearch'):
        decision = await mw.on_check_permission(
            None,
            {'tool_call': SimpleNamespace(name=name), 'tool': SimpleNamespace(is_mcp=False)},
            allow_next,
        )
        assert decision.behavior == PermissionBehavior.DENY

