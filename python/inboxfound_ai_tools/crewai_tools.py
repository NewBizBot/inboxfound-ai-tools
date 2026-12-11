"""CrewAI tool adapter for InboxFound (with zero-dependency fallback)."""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Callable, Mapping

from .langchain_tools import _build_pydantic_schemas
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
class CrewAIToolSpec:
    """Duck-typed CrewAI-compatible tool returned when `crewai` is not installed."""

    name: ToolName
    description: str
    args_schema: dict[str, Any]
    _runner: Callable[..., str]

    def _run(self, **kwargs: Any) -> str:
        return self._runner(**kwargs)

    def run(self, tool_input: Mapping[str, Any] | None = None, **kwargs: Any) -> str:
        merged: dict[str, Any] = {}
        if isinstance(tool_input, Mapping):
            merged.update(tool_input)
        merged.update(kwargs)
        return self._run(**merged)

    def __call__(self, *args: Any, **kwargs: Any) -> str:
        if args and len(args) == 1 and isinstance(args[0], Mapping) and not kwargs:
            return self.run(args[0])
        return self._run(**kwargs)


def get_crewai_tools(
    client: Any,
    *,
    low_balance_threshold_usd: float = DEFAULT_LOW_BALANCE_THRESHOLD_USD,
    throw_on_error: bool = False,
) -> list[Any]:
    """Return 4 CrewAI tools bound to an InboxFound client.

    Returns concrete `crewai.tools.BaseTool` subclass instances when `crewai` is installed,
    or clean duck-typed `CrewAIToolSpec` objects (`name`, `description`, `args_schema`, `_run`, `run`)
    otherwise.
    """

    def _run_find(
        domain: str,
        name: str | None = None,
        first_name: str | None = None,
        last_name: str | None = None,
    ) -> str:
        return json.dumps(
            execute_find_work_email(
                client,
                domain=domain,
                name=name,
                first_name=first_name,
                last_name=last_name,
                throw_on_error=throw_on_error,
            ),
            separators=(",", ":"),
        )

    def _run_verify(email: str) -> str:
        return json.dumps(
            execute_verify_email(
                client,
                email=email,
                throw_on_error=throw_on_error,
            ),
            separators=(",", ":"),
        )

    def _run_rescue(email: str, upstream_status: str) -> str:
        return json.dumps(
            execute_rescue_catchall_email(
                client,
                email=email,
                upstream_status=upstream_status,
                throw_on_error=throw_on_error,
            ),
            separators=(",", ":"),
        )

    def _run_balance() -> str:
        return json.dumps(
            execute_check_balance(
                client,
                low_balance_threshold_usd=low_balance_threshold_usd,
                throw_on_error=throw_on_error,
            ),
            separators=(",", ":"),
        )

    runners: dict[ToolName, Callable[..., str]] = {
        "inboxfound_find_work_email": _run_find,
        "inboxfound_verify_email": _run_verify,
        "inboxfound_rescue_catchall_email": _run_rescue,
        "inboxfound_check_balance": _run_balance,
    }

    try:
        from crewai.tools import BaseTool  # type: ignore[import-not-found]
    except ImportError:
        BaseTool = None

    if BaseTool is not None:
        pydantic_schemas = _build_pydantic_schemas()
        tools: list[Any] = []
        for definition in TOOL_DEFINITIONS:
            runner = runners[definition.name]
            annotations: dict[str, Any] = {"name": str, "description": str}
            class_attrs: dict[str, Any] = {
                "__annotations__": annotations,
                "name": definition.name,
                "description": definition.description,
                "_run": lambda _self, _fn=runner, **kw: _fn(**kw),
            }
            if definition.name in pydantic_schemas:
                annotations["args_schema"] = type[Any]
                class_attrs["args_schema"] = pydantic_schemas[definition.name]
            cls_name = "".join(part.capitalize() for part in definition.name.split("_")) + "Tool"
            tool_cls = type(cls_name, (BaseTool,), class_attrs)
            tools.append(tool_cls())
        return tools

    return [
        CrewAIToolSpec(
            name=definition.name,
            description=definition.description,
            args_schema=deepcopy(definition.json_schema),
            _runner=runners[definition.name],
        )
        for definition in TOOL_DEFINITIONS
    ]
