"""LangChain Python tool adapter for InboxFound (with zero-dependency fallback)."""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Callable, Mapping

from .schemas import (
    DEFAULT_LOW_BALANCE_THRESHOLD_USD,
    TOOL_DEFINITIONS,
    ToolName,
    execute_check_balance,
    execute_find_work_email,
    execute_rescue_catchall_email,
    execute_verify_email,
)


@dataclass(frozen=True)
class LangChainToolSpec:
    """Callable tool specification returned when `langchain_core` is not installed."""

    name: ToolName
    description: str
    args_schema: dict[str, Any]
    func: Callable[..., str]

    def invoke(self, tool_input: Mapping[str, Any] | None = None, **kwargs: Any) -> str:
        """Invoke the tool with a mapping (LangChain `.invoke({...})` style) or keyword args."""
        merged: dict[str, Any] = {}
        if isinstance(tool_input, Mapping):
            merged.update(tool_input)
        merged.update(kwargs)
        return self.func(**merged)

    def __call__(self, *args: Any, **kwargs: Any) -> str:
        if args and len(args) == 1 and isinstance(args[0], Mapping) and not kwargs:
            return self.invoke(args[0])
        return self.func(*args, **kwargs)


def _build_pydantic_schemas() -> dict[ToolName, Any]:
    """Build Pydantic BaseModel schemas for LangChain StructuredTool when pydantic is installed."""
    try:
        from pydantic import BaseModel, Field  # type: ignore[import-not-found]
    except ImportError:
        return {}

    class FindWorkEmailArgs(BaseModel):
        domain: str = Field(
            ...,
            description="Company domain or website URL (e.g., 'example.com').",
        )
        name: str | None = Field(
            default=None,
            description="Person's full name (e.g., 'Rachel Okafor').",
        )
        first_name: str | None = Field(
            default=None,
            description="Person's first name (pair with 'last_name' when 'name' is omitted).",
        )
        last_name: str | None = Field(
            default=None,
            description="Person's last name (pair with 'first_name' when 'name' is omitted).",
        )

    class VerifyEmailArgs(BaseModel):
        email: str = Field(
            ...,
            description="Email address to live-verify (e.g., 'rachel@example.com').",
        )

    class RescueCatchAllArgs(BaseModel):
        email: str = Field(
            ...,
            description="Email address previously checked by an upstream verifier.",
        )
        upstream_status: str = Field(
            ...,
            description=(
                "Upstream verifier status (e.g., 'catch_all', 'accept_all', 'risky', "
                "'unknown', 'valid', 'invalid'). Already-decided rows skip at $0.00."
            ),
        )

    class CheckBalanceArgs(BaseModel):
        pass

    return {
        "inboxfound_find_work_email": FindWorkEmailArgs,
        "inboxfound_verify_email": VerifyEmailArgs,
        "inboxfound_rescue_catchall_email": RescueCatchAllArgs,
        "inboxfound_check_balance": CheckBalanceArgs,
    }


def get_langchain_tools(
    client: Any,
    *,
    low_balance_threshold_usd: float = DEFAULT_LOW_BALANCE_THRESHOLD_USD,
    throw_on_error: bool = False,
) -> list[Any]:
    """Return 4 LangChain tools bound to an InboxFound client.

    Returns native `langchain_core.tools.StructuredTool` instances when `langchain_core`
    is installed, or clean callable `LangChainToolSpec` objects otherwise.
    """

    def _find_work_email(
        domain: str,
        name: str | None = None,
        first_name: str | None = None,
        last_name: str | None = None,
    ) -> str:
        res = execute_find_work_email(
            client,
            domain=domain,
            name=name,
            first_name=first_name,
            last_name=last_name,
            throw_on_error=throw_on_error,
        )
        return json.dumps(res, separators=(",", ":"))

    def _verify_email(email: str) -> str:
        res = execute_verify_email(
            client,
            email=email,
            throw_on_error=throw_on_error,
        )
        return json.dumps(res, separators=(",", ":"))

    def _rescue_catchall_email(email: str, upstream_status: str) -> str:
        res = execute_rescue_catchall_email(
            client,
            email=email,
            upstream_status=upstream_status,
            throw_on_error=throw_on_error,
        )
        return json.dumps(res, separators=(",", ":"))

    def _check_balance() -> str:
        res = execute_check_balance(
            client,
            low_balance_threshold_usd=low_balance_threshold_usd,
            throw_on_error=throw_on_error,
        )
        return json.dumps(res, separators=(",", ":"))

    handlers: dict[ToolName, Callable[..., str]] = {
        "inboxfound_find_work_email": _find_work_email,
        "inboxfound_verify_email": _verify_email,
        "inboxfound_rescue_catchall_email": _rescue_catchall_email,
        "inboxfound_check_balance": _check_balance,
    }

    try:
        from langchain_core.tools import StructuredTool  # type: ignore[import-not-found]
    except ImportError:
        StructuredTool = None

    if StructuredTool is not None:
        pydantic_schemas = _build_pydantic_schemas()
        tools: list[Any] = []
        for definition in TOOL_DEFINITIONS:
            kwargs: dict[str, Any] = {
                "func": handlers[definition.name],
                "name": definition.name,
                "description": definition.description,
            }
            if definition.name in pydantic_schemas:
                kwargs["args_schema"] = pydantic_schemas[definition.name]
            tools.append(StructuredTool.from_function(**kwargs))
        return tools

    return [
        LangChainToolSpec(
            name=definition.name,
            description=definition.description,
            args_schema=deepcopy(definition.json_schema),
            func=handlers[definition.name],
        )
        for definition in TOOL_DEFINITIONS
    ]
