"""Unit tests for all 4 InboxFound Python AI agent adapters, schemas, and $0 catch-all filter."""

from __future__ import annotations

import asyncio
import json
import sys
import types
from dataclasses import dataclass, field
from typing import Any

import pytest

from inboxfound_ai_tools import (
    JSON_SCHEMAS,
    TOOL_DEFINITIONS,
    CrewAIToolSpec,
    LangChainToolSpec,
    OpenAIFunctionTool,
    as_function_tools,
    dispatch_tool_call,
    execute_tool_use_block,
    format_account_for_agent,
    format_find_for_agent,
    format_verify_for_agent,
    get_anthropic_tools,
    get_chat_completion_tools,
    get_crewai_tools,
    get_langchain_tools,
    get_openai_tool_schemas,
    handle_tool_use,
    should_skip_upstream_status,
)

TEST_TOKEN = "ak_test_synthetic_token_00000000"


# ---------------------------------------------------------------------------
# Dataclass test doubles matching `inboxfound-python` models 1:1
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class FakeEstimates:
    finds: int = 500
    verifies: int = 2000


@dataclass(frozen=True)
class FakeRates:
    find_micros: int = 8000
    verify_micros: int = 2000
    find_charging_enabled: bool = True


@dataclass(frozen=True)
class FakeAccountInfo:
    id: str = "acct_test_001"
    currency: str = "USD"
    available_micros: int = 4_000_000
    purchased_micros: int = 4_000_000
    reserved_micros: int = 0
    estimates: FakeEstimates = field(default_factory=FakeEstimates)
    rates: FakeRates = field(default_factory=FakeRates)
    scopes: list[str] = field(default_factory=lambda: ["find", "verify"])
    auto_top_up_enabled: bool = False
    checked_at: str = "2026-12-11T14:00:00Z"


@dataclass(frozen=True)
class FakeFindResult:
    operation: str = "find"
    email: str | None = "rachel@example.com"
    status: str = "found"
    reason: str = "qualified"
    confidence: str | None = "high"
    mailbox: str = "valid"
    provider: str | None = "google_workspace"
    domain: str | None = "example.com"
    role: bool = False
    free: bool = False
    disposable: bool = False


@dataclass(frozen=True)
class FakeVerifyResult:
    operation: str = "verify"
    email: str | None = "rachel@example.com"
    status: str = "valid"
    reason: str = "profile_linked"
    provider: str | None = "google_workspace"
    domain: str | None = "example.com"
    catch_all: bool | None = True
    role: bool = False
    free: bool = False
    disposable: bool = False
    retryable: bool = False
    checked_at: str | None = "2026-12-11T14:01:00Z"


@dataclass(frozen=True)
class FakeJobResponse:
    id: str | None
    operation: str
    execution_state: str
    billing: str
    charged_micros: int
    rate_micros: int
    result: Any
    skipped_upstream: bool = False
    upstream_status: str | None = None


class FakeInboxFoundError(Exception):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        code: str | None = None,
        request_id: str | None = None,
        retry_after: float | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.request_id = request_id
        self.retry_after = retry_after


class InsufficientBalanceError(FakeInboxFoundError):
    pass


class AuthenticationError(FakeInboxFoundError):
    pass


class RateLimitError(FakeInboxFoundError):
    pass


class FakeInboxFoundClient:
    """Mock matching `inboxfound.InboxFound` method signatures."""

    def __init__(self) -> None:
        self.account_calls: int = 0
        self.find_calls: list[dict[str, Any]] = []
        self.verify_calls: list[dict[str, Any]] = []
        self.next_account: Any = FakeAccountInfo()
        self.next_find: Any = FakeJobResponse(
            id="job_find_001",
            operation="find",
            execution_state="complete",
            billing="charged",
            charged_micros=8000,
            rate_micros=8000,
            result=FakeFindResult(),
        )
        self.next_verify: Any = FakeJobResponse(
            id="job_verify_001",
            operation="verify",
            execution_state="complete",
            billing="charged",
            charged_micros=2000,
            rate_micros=2000,
            result=FakeVerifyResult(),
        )
        self.raise_on_find: Exception | None = None
        self.raise_on_verify: Exception | None = None

    def account(self) -> Any:
        self.account_calls += 1
        return self.next_account

    def find(
        self,
        domain: str,
        *,
        name: str | None = None,
        first_name: str | None = None,
        last_name: str | None = None,
    ) -> Any:
        self.find_calls.append(
            {
                "domain": domain,
                "name": name,
                "first_name": first_name,
                "last_name": last_name,
            }
        )
        if self.raise_on_find is not None:
            raise self.raise_on_find
        return self.next_find

    def verify(
        self,
        email: str,
        *,
        upstream_status: str | None = None,
        only_catch_all_or_risky: bool = False,
    ) -> Any:
        self.verify_calls.append(
            {
                "email": email,
                "upstream_status": upstream_status,
                "only_catch_all_or_risky": only_catch_all_or_risky,
            }
        )
        if self.raise_on_verify is not None:
            raise self.raise_on_verify
        return self.next_verify


# ---------------------------------------------------------------------------
# Schema & Formatter Tests
# ---------------------------------------------------------------------------


def test_canonical_json_schemas_are_valid() -> None:
    assert len(TOOL_DEFINITIONS) == 4
    assert [d.name for d in TOOL_DEFINITIONS] == [
        "inboxfound_find_work_email",
        "inboxfound_verify_email",
        "inboxfound_rescue_catchall_email",
        "inboxfound_check_balance",
    ]
    for definition in TOOL_DEFINITIONS:
        schema = JSON_SCHEMAS[definition.name]
        assert schema["type"] == "object"
        assert schema["additionalProperties"] is False
        assert isinstance(schema["required"], list)
        for req in schema["required"]:
            assert req in schema["properties"]
        assert len(definition.description) > 25
        if definition.strict:
            assert sorted(schema["properties"].keys()) == sorted(schema["required"])


def test_formatters_support_dataclasses_and_plain_dicts() -> None:
    # Dataclass formatting
    found = format_find_for_agent(FakeInboxFoundClient().next_find)
    assert found["ok"] is True
    assert found["found"] is True
    assert found["email"] == "rachel@example.com"
    assert found["safe_to_send"] is True
    assert found["charged_usd"] == 0.008

    verified = format_verify_for_agent(FakeInboxFoundClient().next_verify)
    assert verified["ok"] is True
    assert verified["catch_all_resolved"] is True
    assert verified["safe_to_send"] is True
    assert verified["charged_usd"] == 0.002

    acct = format_account_for_agent(
        FakeAccountInfo(available_micros=500_000),
        low_balance_threshold_usd=1.0,
    )
    assert acct["available_usd"] == 0.5
    assert acct["low_balance_warning"] is True
    assert acct["auto_top_up_enabled"] is False

    # Plain REST-style camelCase dict formatting
    acct_dict = format_account_for_agent(
        {
            "id": "acct_dict_01",
            "currency": "USD",
            "availableMicros": 2_500_000,
            "purchasedMicros": 4_000_000,
            "reservedMicros": 0,
            "estimates": {"finds": 312, "verifies": 1250},
            "rates": {"findMicros": 8000, "verifyMicros": 2000, "findChargingEnabled": True},
            "scopes": ["find", "verify"],
            "autoTopUpEnabled": False,
            "checkedAt": "2026-12-11T14:00:00Z",
        }
    )
    assert acct_dict["available_usd"] == 2.5
    assert acct_dict["low_balance_warning"] is False
    assert acct_dict["estimated_verifies_remaining"] == 1250


def test_catchall_second_pass_classifier() -> None:
    assert should_skip_upstream_status("valid") is True
    assert should_skip_upstream_status("Deliverable") is True
    assert should_skip_upstream_status("invalid") is True
    assert should_skip_upstream_status("hard-bounce") is True
    assert should_skip_upstream_status("disposable") is True

    assert should_skip_upstream_status("catch_all") is False
    assert should_skip_upstream_status("Accept-All") is False
    assert should_skip_upstream_status("risky") is False
    assert should_skip_upstream_status("unknown") is False
    assert should_skip_upstream_status("tempfail") is False


# ---------------------------------------------------------------------------
# OpenAI Agents SDK / Responses API Adapter Tests
# ---------------------------------------------------------------------------


def test_openai_adapter_schemas_dispatch_and_async_function_tools() -> None:
    client = FakeInboxFoundClient()
    responses_tools = get_openai_tool_schemas()
    chat_tools = get_chat_completion_tools()
    assert len(responses_tools) == 4
    assert len(chat_tools) == 4
    assert responses_tools[0]["type"] == "function"
    assert chat_tools[1]["function"]["name"] == "inboxfound_verify_email"

    # Dispatch full name & split first/last name
    out_full = json.loads(
        dispatch_tool_call(
            client,
            "inboxfound_find_work_email",
            json.dumps({"name": "Rachel Okafor", "domain": "example.com"}),
        )
    )
    assert out_full["ok"] is True
    assert out_full["email"] == "rachel@example.com"
    assert client.find_calls[-1] == {
        "domain": "example.com",
        "name": "Rachel Okafor",
        "first_name": None,
        "last_name": None,
    }

    out_split = json.loads(
        dispatch_tool_call(
            client,
            "inboxfound_find_work_email",
            {"first_name": "Rachel", "last_name": "Okafor", "domain": "example.com"},
        )
    )
    assert out_split["ok"] is True
    assert client.find_calls[-1] == {
        "domain": "example.com",
        "name": None,
        "first_name": "Rachel",
        "last_name": "Okafor",
    }

    # Function tools fallback + async on_invoke_tool
    fn_tools = as_function_tools(client)
    assert len(fn_tools) == 4
    assert isinstance(fn_tools[0], OpenAIFunctionTool)

    rescue_tool = next(t for t in fn_tools if t.name == "inboxfound_rescue_catchall_email")
    skipped_json = asyncio.run(
        rescue_tool.on_invoke_tool(
            None,
            json.dumps({"email": "alex@example.com", "upstream_status": "valid"}),
        )
    )
    skipped = json.loads(skipped_json)
    assert skipped["ok"] is True
    assert skipped["skipped_upstream"] is True
    assert skipped["charged_usd"] == 0.0
    assert skipped["safe_to_send"] is True
    assert len(client.verify_calls) == 0

    rescued_json = rescue_tool.invoke(
        {"email": "rachel@example.com", "upstream_status": "catch_all"}
    )
    rescued = json.loads(rescued_json)
    assert rescued["ok"] is True
    assert rescued["skipped_upstream"] is False
    assert rescued["catch_all_resolved"] is True
    assert len(client.verify_calls) == 1
    assert client.verify_calls[0]["only_catch_all_or_risky"] is True


# ---------------------------------------------------------------------------
# LangChain Python Adapter Tests
# ---------------------------------------------------------------------------


def test_langchain_adapter_fallback_and_catchall_skip() -> None:
    client = FakeInboxFoundClient()
    tools = get_langchain_tools(client)
    assert len(tools) == 4
    assert all(isinstance(t, LangChainToolSpec) for t in tools)

    by_name = {t.name: t for t in tools}
    bal = json.loads(by_name["inboxfound_check_balance"].invoke({}))
    assert bal["ok"] is True
    assert bal["available_usd"] == 4.0
    assert client.account_calls == 1

    skipped = json.loads(
        by_name["inboxfound_rescue_catchall_email"].invoke(
            {"email": "bounce@example.com", "upstream_status": "bounce"}
        )
    )
    assert skipped["skipped_upstream"] is True
    assert skipped["status"] == "invalid"
    assert skipped["safe_to_send"] is False
    assert len(client.verify_calls) == 0

    verified = json.loads(
        by_name["inboxfound_verify_email"](email="rachel@example.com")
    )
    assert verified["ok"] is True
    assert verified["status"] == "valid"
    assert len(client.verify_calls) == 1


def test_langchain_adapter_uses_structured_tool_when_installed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created: list[dict[str, Any]] = []

    class StubStructuredTool:
        def __init__(self, **kwargs: Any) -> None:
            self.__dict__.update(kwargs)

        @classmethod
        def from_function(cls, **kwargs: Any) -> StubStructuredTool:
            created.append(kwargs)
            return cls(**kwargs)

    fake_pkg = types.ModuleType("langchain_core")
    fake_tools_mod = types.ModuleType("langchain_core.tools")
    fake_tools_mod.StructuredTool = StubStructuredTool  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "langchain_core", fake_pkg)
    monkeypatch.setitem(sys.modules, "langchain_core.tools", fake_tools_mod)

    client = FakeInboxFoundClient()
    tools = get_langchain_tools(client)
    assert len(tools) == 4
    assert all(isinstance(t, StubStructuredTool) for t in tools)
    assert len(created) == 4


# ---------------------------------------------------------------------------
# CrewAI Adapter Tests
# ---------------------------------------------------------------------------


def test_crewai_adapter_fallback_and_basetool_subclass(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = FakeInboxFoundClient()
    fallback_tools = get_crewai_tools(client)
    assert len(fallback_tools) == 4
    assert all(isinstance(t, CrewAIToolSpec) for t in fallback_tools)

    rescue = next(t for t in fallback_tools if t.name == "inboxfound_rescue_catchall_email")
    skipped = json.loads(rescue.run(email="alex@example.com", upstream_status="deliverable"))
    assert skipped["skipped_upstream"] is True
    assert skipped["charged_micros"] == 0
    assert len(client.verify_calls) == 0

    rescued = json.loads(rescue._run(email="rachel@example.com", upstream_status="risky"))
    assert rescued["ok"] is True
    assert rescued["skipped_upstream"] is False
    assert len(client.verify_calls) == 1

    # Simulate crewai.tools.BaseTool installed
    class StubBaseTool:
        name: str = ""
        description: str = ""

        def run(self, **kwargs: Any) -> str:
            return self._run(**kwargs)  # type: ignore[attr-defined]

    fake_crewai = types.ModuleType("crewai")
    fake_crewai_tools = types.ModuleType("crewai.tools")
    fake_crewai_tools.BaseTool = StubBaseTool  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "crewai", fake_crewai)
    monkeypatch.setitem(sys.modules, "crewai.tools", fake_crewai_tools)

    native_tools = get_crewai_tools(client)
    assert len(native_tools) == 4
    assert all(isinstance(t, StubBaseTool) for t in native_tools)
    bal_tool = next(t for t in native_tools if t.name == "inboxfound_check_balance")
    assert json.loads(bal_tool.run())["available_usd"] == 4.0


# ---------------------------------------------------------------------------
# Anthropic Python SDK Adapter Tests
# ---------------------------------------------------------------------------


def test_anthropic_adapter_tools_and_tool_result_blocks() -> None:
    client = FakeInboxFoundClient()
    tools = get_anthropic_tools()
    assert len(tools) == 4
    assert tools[0]["input_schema"]["type"] == "object"
    assert tools[0]["input_schema"]["additionalProperties"] is False

    # Direct structured result
    direct = handle_tool_use(
        client,
        "inboxfound_verify_email",
        {"email": "rachel@example.com"},
    )
    assert direct["ok"] is True
    assert direct["safe_to_send"] is True

    # tool_result block via tool_use_id
    block_res = handle_tool_use(
        client,
        "inboxfound_rescue_catchall_email",
        {"email": "alex@example.com", "upstream_status": "valid"},
        tool_use_id="toolu_py_001",
    )
    assert block_res["type"] == "tool_result"
    assert block_res["tool_use_id"] == "toolu_py_001"
    assert block_res["is_error"] is False
    assert json.loads(block_res["content"])["skipped_upstream"] is True

    # ToolUseBlock object helper
    @dataclass
    class FakeToolUseBlock:
        id: str
        name: str
        input: dict[str, Any]

    unknown_res = execute_tool_use_block(
        client,
        FakeToolUseBlock(id="toolu_py_002", name="unknown_tool", input={}),
    )
    assert unknown_res["is_error"] is True
    assert json.loads(unknown_res["content"])["error_code"] == "unknown_tool"


# ---------------------------------------------------------------------------
# Error Safety, Secret Redaction & Minimal Duck-Typed Client Compatibility
# ---------------------------------------------------------------------------


def test_error_safety_secret_redaction_and_minimal_client() -> None:
    client = FakeInboxFoundClient()

    # Validation error when name and first/last are omitted
    val_err = handle_tool_use(
        client,
        "inboxfound_find_work_email",
        {"domain": "example.com"},
    )
    assert val_err["ok"] is False
    assert val_err["error_code"] == "validation_error"
    assert val_err["retryable"] is False

    # 402 InsufficientBalanceError
    client.raise_on_find = InsufficientBalanceError(
        "Insufficient balance", status_code=402, code="insufficient_balance", request_id="req_402"
    )
    err402 = json.loads(
        dispatch_tool_call(
            client,
            "inboxfound_find_work_email",
            {"name": "Rachel Okafor", "domain": "example.com"},
        )
    )
    assert err402["ok"] is False
    assert err402["error_code"] == "insufficient_balance"
    assert err402["http_status"] == 402
    assert err402["retryable"] is False

    # 401 secret redaction
    client.raise_on_verify = AuthenticationError(
        f"Invalid credentials Bearer {TEST_TOKEN}", status_code=401, code="invalid_api_key"
    )
    err401_block = handle_tool_use(
        client,
        "inboxfound_verify_email",
        {"email": "rachel@example.com"},
        tool_use_id="toolu_401",
    )
    assert err401_block["is_error"] is True
    assert TEST_TOKEN not in err401_block["content"]
    assert json.loads(err401_block["content"])["error_code"] == "authentication_error"

    # 429 rate limit
    client.raise_on_verify = RateLimitError(
        "Too many requests", status_code=429, code="rate_limited", retry_after=2.5
    )
    err429 = json.loads(
        dispatch_tool_call(client, "inboxfound_verify_email", {"email": "rachel@example.com"})
    )
    assert err429["ok"] is False
    assert err429["retryable"] is True
    assert err429["retry_after_seconds"] == 2.5

    # Invalid JSON string arguments
    bad_json = json.loads(
        dispatch_tool_call(client, "inboxfound_verify_email", "{broken json")
    )
    assert bad_json["ok"] is False
    assert bad_json["error_code"] == "invalid_json_arguments"

    # Minimal duck-typed client that only accepts verify(email) without extra kwargs
    class MinimalClient:
        def __init__(self) -> None:
            self.emails: list[str] = []

        def verify(self, email: str) -> dict[str, Any]:
            self.emails.append(email)
            return {
                "id": "job_min_1",
                "operation": "verify",
                "execution_state": "complete",
                "billing": "charged",
                "charged_micros": 2000,
                "rate_micros": 2000,
                "result": {
                    "operation": "verify",
                    "email": email,
                    "status": "valid",
                    "reason": "profile_linked",
                    "provider": "microsoft_365",
                    "domain": "example.com",
                    "catch_all": True,
                    "role": False,
                    "free": False,
                    "disposable": False,
                    "retryable": False,
                    "checked_at": "2026-12-11T14:02:00Z",
                },
            }

    minimal = MinimalClient()
    res = handle_tool_use(
        minimal,
        "inboxfound_rescue_catchall_email",
        {"email": "rachel@example.com", "upstream_status": "accept_all"},
    )
    assert res["ok"] is True
    assert res["catch_all_resolved"] is True
    assert minimal.emails == ["rachel@example.com"]


def test_openai_as_function_tools_uses_sdk_when_installed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class StubFunctionTool:
        def __init__(self, **kwargs: Any) -> None:
            self.__dict__.update(kwargs)

    fake_agents = types.ModuleType("agents")
    fake_agents.FunctionTool = StubFunctionTool  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "agents", fake_agents)

    client = FakeInboxFoundClient()
    tools = as_function_tools(client)
    assert len(tools) == 4
    assert all(isinstance(t, StubFunctionTool) for t in tools)

    bal_tool = next(t for t in tools if t.name == "inboxfound_check_balance")
    out = json.loads(asyncio.run(bal_tool.on_invoke_tool(None, "{}")))
    assert out["ok"] is True
    assert out["available_usd"] == 4.0


def test_unresolved_zero_dollar_outcomes_and_throw_on_error() -> None:
    unresolved_verify = format_verify_for_agent(
        FakeJobResponse(
            id="job_v_unres",
            operation="verify",
            execution_state="complete",
            billing="released",
            charged_micros=0,
            rate_micros=2000,
            result=FakeVerifyResult(
                status="catch_all",
                reason="catch_all_domain",
                provider="self_hosted",
                catch_all=True,
            ),
        )
    )
    assert unresolved_verify["ok"] is True
    assert unresolved_verify["safe_to_send"] is False
    assert unresolved_verify["catch_all_resolved"] is False
    assert unresolved_verify["charged_usd"] == 0.0

    not_found = format_find_for_agent(
        FakeJobResponse(
            id="job_f_miss",
            operation="find",
            execution_state="complete",
            billing="released",
            charged_micros=0,
            rate_micros=8000,
            result=FakeFindResult(
                email=None,
                status="not_found",
                reason="all_rejected",
                confidence=None,
                mailbox="invalid",
            ),
        )
    )
    assert not_found["found"] is False
    assert not_found["safe_to_send"] is False
    assert not_found["charged_usd"] == 0.0

    client = FakeInboxFoundClient()
    with pytest.raises(ValueError):
        handle_tool_use(
            client,
            "inboxfound_verify_email",
            {"email": "not-an-email"},
            throw_on_error=True,
        )
