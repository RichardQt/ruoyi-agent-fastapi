# -*- coding: utf-8 -*-
"""Read-only tool policy for the sidecar."""
from datetime import datetime, timezone
from typing import Any, Callable

from agentscope.middleware import MiddlewareBase
from agentscope.permission import PermissionBehavior, PermissionDecision
from agentscope.tool import FunctionTool

ALLOWED_TOOL_NAMES = frozenset(
    {
        'Read',
        'Glob',
        'Grep',
        'Skill',
        'TaskCreate',
        'TaskList',
        'TaskGet',
        'TaskUpdate',
        'get_current_time',
    },
)
DENIED_TOOL_NAMES = frozenset({'Bash', 'PowerShell', 'Write', 'Edit', 'ResetTools', 'reset_tools'})


class SafeToolMiddleware(MiddlewareBase):
    """Allow read-only built-in tools, skills, and MCP tools (subject to HITL)."""

    async def on_check_permission(
        self,
        agent: Any,
        input_kwargs: dict[str, Any],
        next_handler: Callable[..., Any],
    ) -> PermissionDecision:
        """Return an explicit allow/deny decision, or delegate MCP tools."""
        del agent
        tool_call = input_kwargs.get('tool_call')
        tool = input_kwargs.get('tool')
        name = getattr(tool_call, 'name', '') if tool_call is not None else ''
        if name in DENIED_TOOL_NAMES:
            return PermissionDecision(
                behavior=PermissionBehavior.DENY,
                message=f'Tool {name!r} is disabled (explicitly denied).',
                decision_reason='The sidecar runs with a read-only tool policy.',
            )
        if name in ALLOWED_TOOL_NAMES:
            return PermissionDecision(
                behavior=PermissionBehavior.ALLOW,
                message=f'{name} is allowed by the read-only policy.',
            )
        if tool is not None and getattr(tool, 'is_mcp', False) and name.startswith('mcp__'):
            return await next_handler()
        return PermissionDecision(
            behavior=PermissionBehavior.DENY,
            message=f'Tool {name!r} is disabled (not in the read-only allowlist).',
            decision_reason='The sidecar runs with a read-only tool policy.',
        )


def get_current_time() -> str:
    """Return the current UTC time in ISO 8601 format.

    Returns:
        str: The current UTC timestamp.
    """
    return datetime.now(timezone.utc).isoformat()


async def read_only_tools(user_id: str, agent_id: str, session_id: str) -> list[FunctionTool]:
    """Expose the harmless demo tool to every agent."""
    del user_id, agent_id, session_id
    return [FunctionTool(get_current_time, is_read_only=True)]


async def safe_agent_middlewares(
    user_id: str,
    agent_id: str,
    session_id: str,
    workspace: Any,
) -> list[MiddlewareBase]:
    """Attach the read-only policy to every agent instance."""
    del user_id, agent_id, session_id, workspace
    return [SafeToolMiddleware()]
