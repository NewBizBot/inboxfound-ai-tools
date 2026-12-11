"""OpenAI Agents SDK & OpenAI Responses / Chat Completions tool adapters for InboxFound."""

from __future__ import annotations

import asyncio
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from .schemas import (
    DEFAULT_LOW_BALANCE_THRESHOLD_USD,
    TOOL_DEFINITIONS,
    ToolName,
    execute_tool_json,
)


def get_responses_tools() -> list[dict[str, Any]]:
    """Return OpenAI Responses API function tool schemas (`client.responses.create(tools=...)`)."""
    return [
        {
            "type": "function",
            "name": definition.name,
            "description": definition.description,
            "parameters": deepcopy(definition.json_schema),
            "strict": definition.strict,
        }
        for definition in TOOL_DEFINITIONS
    ]


def get_openai_tool_schemas() -> list[dict[str, Any]]:
    """Alias for `get_responses_tools()` returning OpenAI Responses API function schemas."""
    return get_responses_tools()


def get_chat_completion_tools() -> list[dict[str, Any]]:
    """Return OpenAI Chat Completions API function tool schemas."""
    return [
        {
            "type": "function",
            "function": {
                "name": definition.name,
                "description": definition.description,
                "parameters": deepcopy(definition.json_schema),
                "strict": definition.strict,
            },
        }
        for definition in TOOL_DEFINITIONS
    ]


def dispatch_tool_call(
    client: Any,
    name: str,
    arguments: Any = None,
    *,
    low_balance_threshold_usd: float = DEFAULT_LOW_BALANCE_THRESHOLD_USD,
    throw_on_error: bool = False,
) -> str:
    """Execute an OpenAI tool call by name and JSON string (or dict) arguments.

    Returns a compact JSON string ready for `function_call_output["output"]`
    or a Chat Completions `tool` message.
    """
    return execute_tool_json(
        client,
        name,
        arguments,
        low_balance_threshold_usd=low_balance_threshold_usd,
        throw_on_error=throw_on_error,
    )


@dataclass(frozen=True)
class OpenAIFunctionTool:
    """Duck-typed fallback matching `agents.FunctionTool` when `openai-agents` is not installed."""

    name: ToolName
    description: str
    params_json_schema: dict[str, Any]
    on_invoke_tool: Callable[[Any, str], Awaitable[str]]
    strict_json_schema: bool = False
    _sync_invoke: Callable[[Any], str] | None = None

    def invoke(self, arguments: Any = None) -> str:
        """Synchronously invoke the tool with a JSON string or dict."""
        if self._sync_invoke is None:  # pragma: no cover
            raise RuntimeError("Sync invoker is not configured.")
        return self._sync_invoke(arguments)


def as_function_tools(
    client: Any,
    *,
    low_balance_threshold_usd: float = DEFAULT_LOW_BALANCE_THRESHOLD_USD,
    throw_on_error: bool = False,
) -> list[Any]:
    """Build OpenAI Agents SDK `FunctionTool` objects (or zero-dep `OpenAIFunctionTool` fallbacks).

    When `openai-agents` (`agents`) is installed, returns native `agents.FunctionTool` instances
    ready to pass directly to `Agent(name=..., tools=as_function_tools(client))`.
    Otherwise returns `OpenAIFunctionTool` objects with the exact same `name`, `description`,
    `params_json_schema`, and async `on_invoke_tool(ctx, args_json)` interface.
    """
    try:
        from agents import FunctionTool as SdkFunctionTool  # type: ignore[import-not-found]
    except ImportError:
        SdkFunctionTool = None

    tools: list[Any] = []
    for definition in TOOL_DEFINITIONS:
        tool_name = definition.name

        def _make_handlers(
            bound_name: ToolName,
        ) -> tuple[Callable[[Any, str], Awaitable[str]], Callable[[Any], str]]:
            def _sync(args: Any = None) -> str:
                return dispatch_tool_call(
                    client,
                    bound_name,
                    args,
                    low_balance_threshold_usd=low_balance_threshold_usd,
                    throw_on_error=throw_on_error,
                )

            async def _on_invoke(_ctx: Any, args_json: str) -> str:
                return await asyncio.to_thread(_sync, args_json)

            return _on_invoke, _sync

        on_invoke, sync_invoke = _make_handlers(tool_name)
        schema = deepcopy(definition.json_schema)

        if SdkFunctionTool is not None:
            tools.append(
                SdkFunctionTool(
                    name=tool_name,
                    description=definition.description,
                    params_json_schema=schema,
                    on_invoke_tool=on_invoke,
                    strict_json_schema=definition.strict,
                )
            )
        else:
            tools.append(
                OpenAIFunctionTool(
                    name=tool_name,
                    description=definition.description,
                    params_json_schema=schema,
                    on_invoke_tool=on_invoke,
                    strict_json_schema=definition.strict,
                    _sync_invoke=sync_invoke,
                )
            )

    return tools
