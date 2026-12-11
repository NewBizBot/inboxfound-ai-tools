"""Anthropic Python SDK Messages API tool adapter for InboxFound."""

from __future__ import annotations

import json
from copy import deepcopy
from typing import Any, Mapping

from .schemas import (
    DEFAULT_LOW_BALANCE_THRESHOLD_USD,
    TOOL_DEFINITIONS,
    execute_tool,
)


def get_anthropic_tools() -> list[dict[str, Any]]:
    """Return Anthropic Messages API tool definitions (`client.messages.create(tools=...)`)."""
    return [
        {
            "name": definition.name,
            "description": definition.description,
            "input_schema": deepcopy(definition.json_schema),
        }
        for definition in TOOL_DEFINITIONS
    ]


def handle_tool_use(
    client: Any,
    name: str,
    tool_input: Any = None,
    *,
    tool_use_id: str | None = None,
    low_balance_threshold_usd: float = DEFAULT_LOW_BALANCE_THRESHOLD_USD,
    throw_on_error: bool = False,
) -> dict[str, Any]:
    """Execute an Anthropic tool call by name and input dict.

    - When `tool_use_id` is omitted, returns the structured LLM-safe result dict.
    - When `tool_use_id` is supplied, returns a ready-to-send Anthropic `tool_result`
      content block (`{"type": "tool_result", "tool_use_id": ..., "content": ..., "is_error": ...}`).
    """
    result = execute_tool(
        client,
        name,
        tool_input,
        low_balance_threshold_usd=low_balance_threshold_usd,
        throw_on_error=throw_on_error,
    )
    if tool_use_id is not None:
        return {
            "type": "tool_result",
            "tool_use_id": tool_use_id,
            "content": json.dumps(result, separators=(",", ":")),
            "is_error": not bool(result.get("ok", False)),
        }
    return result


def execute_tool_use_block(
    client: Any,
    block: Any,
    *,
    low_balance_threshold_usd: float = DEFAULT_LOW_BALANCE_THRESHOLD_USD,
    throw_on_error: bool = False,
) -> dict[str, Any]:
    """Execute an Anthropic `ToolUseBlock` object or dict and return a `tool_result` block."""
    if isinstance(block, Mapping):
        tool_use_id = str(block.get("id", ""))
        name = str(block.get("name", ""))
        tool_input = block.get("input", {})
    else:
        tool_use_id = str(getattr(block, "id", ""))
        name = str(getattr(block, "name", ""))
        tool_input = getattr(block, "input", {})

    return handle_tool_use(
        client,
        name,
        tool_input,
        tool_use_id=tool_use_id,
        low_balance_threshold_usd=low_balance_threshold_usd,
        throw_on_error=throw_on_error,
    )
