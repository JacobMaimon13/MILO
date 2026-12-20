"""Agents SDK lifecycle hooks for local tool monitoring."""

import json
from typing import Any

from agents import Agent, RunContextWrapper, RunHooks

from agenthub.repositories.monitoring import MonitoringRepository
from agenthub.tools.company_tools import AgentContext


class MonitoringHooks(RunHooks[AgentContext]):
    """Record function-tool starts and completions in application-owned SQLite."""

    def __init__(self, repository: MonitoringRepository) -> None:
        self._repository = repository

    async def on_tool_start(
        self,
        context: RunContextWrapper[AgentContext],
        agent: Agent[AgentContext],
        tool: Any,
    ) -> None:
        del agent
        tool_call_id = getattr(context, "tool_call_id", None)
        arguments = getattr(context, "tool_arguments", None)
        input_json = (
            arguments
            if isinstance(arguments, str)
            else json.dumps(arguments, default=str) if arguments is not None else None
        )
        await self._repository.start_tool(
            run_id=context.context.run_id,
            conversation_id=context.context.conversation_id,
            tool_name=tool.name,
            tool_call_id=tool_call_id,
            input_json=input_json,
        )

    async def on_tool_end(
        self,
        context: RunContextWrapper[AgentContext],
        agent: Agent[AgentContext],
        tool: Any,
        result: Any,
    ) -> None:
        del agent
        await self._repository.finish_tool(
            run_id=context.context.run_id,
            tool_call_id=getattr(context, "tool_call_id", None),
            tool_name=tool.name,
            output_preview=str(result),
        )
