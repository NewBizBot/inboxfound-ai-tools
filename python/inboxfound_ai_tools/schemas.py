"""Canonical schemas, Catch-All Second-Pass $0 filter, formatters, and safe executors."""

from __future__ import annotations

import inspect
import json
import re
from dataclasses import dataclass
from typing import Any, Literal, Mapping, Protocol, runtime_checkable

MICROS_PER_USD = 1_000_000
DEFAULT_LOW_BALANCE_THRESHOLD_USD = 1.0

ToolName = Literal[
    "inboxfound_find_work_email",
    "inboxfound_verify_email",
    "inboxfound_rescue_catchall_email",
    "inboxfound_check_balance",
]

_SEP_RE = re.compile(r"[\s\-/]+")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9_]+")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_BEARER_RE = re.compile(r"\bBearer\s+[A-Za-z0-9._-]+\b", re.IGNORECASE)
_KEY_RE = re.compile(r"\bak_[A-Za-z0-9_-]{8,}\b")


def _micros_to_usd(micros: int | float) -> float:
    return round(float(micros) / MICROS_PER_USD, 6)


def _redact_secrets(text: str) -> str:
    text = _BEARER_RE.sub("Bearer [REDACTED]", text)
    return _KEY_RE.sub("ak_[REDACTED]", text)


def _get(obj: Any, *names: str, default: Any = None) -> Any:
    """Read an attribute or mapping key cleanly from dataclass or dict objects."""
    if obj is None:
        return default
    if isinstance(obj, Mapping):
        for name in names:
            if name in obj and obj[name] is not None:
                return obj[name]
        return default
    for name in names:
        if hasattr(obj, name):
            val = getattr(obj, name)
            if val is not None:
                return val
    return default


@runtime_checkable
class InboxFoundClient(Protocol):
    """Duck-typed protocol matching `inboxfound.InboxFound` (github.com/NewBizBot/inboxfound-python)."""

    def account(self) -> Any: ...

    def find(
        self,
        domain: str,
        *,
        name: str | None = None,
        first_name: str | None = None,
        last_name: str | None = None,
    ) -> Any: ...

    def verify(
        self,
        email: str,
        *,
        upstream_status: str | None = None,
        only_catch_all_or_risky: bool = False,
    ) -> Any: ...


# Upstream statuses that are already definitively deliverable (skip locally at $0.00).
UPSTREAM_DECIDED_VALID: frozenset[str] = frozenset(
    {
        "valid",
        "deliverable",
        "ok",
        "safe",
        "safe_to_send",
        "verified",
        "good",
        "passed",
    }
)

# Upstream statuses that are already definitively undeliverable (skip locally at $0.00).
UPSTREAM_DECIDED_INVALID: frozenset[str] = frozenset(
    {
        "invalid",
        "undeliverable",
        "bounce",
        "bounced",
        "hard_bounce",
        "bad",
        "do_not_mail",
        "disposable",
        "spamtrap",
        "spam_trap",
        "abuse",
        "invalid_syntax",
        "syntax_error",
        "mailbox_not_found",
        "rejected",
        "failed",
        "dead",
        "complainer",
        "toxic",
        "invalid_domain",
        "no_mx",
    }
)

# Upstream statuses that warrant a Catch-All Second-Pass lookup on InboxFound.
CATCH_ALL_OR_RISKY_STATUSES: frozenset[str] = frozenset(
    {
        "catch_all",
        "catchall",
        "accept_all",
        "acceptall",
        "risky",
        "unknown",
        "unverifiable",
        "unverified",
        "inconclusive",
        "tempfail",
        "temp_fail",
        "greylisted",
        "graylisted",
        "timeout",
        "timed_out",
        "temp_error",
        "temporary_error",
        "pending",
        "retry",
        "antispam_system",
        "mail_server_temporary_error",
        "forcible_disconnect",
        "role_based_catch_all",
        "catch_all_valid",
        "ok_for_all",
        "domain_accepts_all",
    }
)


def normalize_upstream_status(status: str | None) -> str:
    """Normalize an upstream verifier status label into lowercase snake_case."""
    if not isinstance(status, str):
        return ""
    cleaned = _SEP_RE.sub("_", status.strip().lower())
    cleaned = _NON_ALNUM_RE.sub("", cleaned)
    return re.sub(r"_+", "_", cleaned).strip("_")


def is_catch_all_or_risky_status(status: str | None) -> bool:
    """Return True when the upstream status should be verified by InboxFound."""
    normalized = normalize_upstream_status(status)
    return bool(normalized) and normalized in CATCH_ALL_OR_RISKY_STATUSES


def classify_upstream_status(
    status: str | None,
) -> Literal["valid", "invalid", "verify", "other_decided"]:
    """Classify an upstream verifier status for Catch-All Second-Pass filtering."""
    normalized = normalize_upstream_status(status)
    if not normalized or normalized in CATCH_ALL_OR_RISKY_STATUSES:
        return "verify"
    if normalized in UPSTREAM_DECIDED_VALID:
        return "valid"
    if normalized in UPSTREAM_DECIDED_INVALID:
        return "invalid"
    return "other_decided"


def should_skip_upstream_status(status: str | None) -> bool:
    """Return True if the upstream status is already decided and should short-circuit at $0.00."""
    return classify_upstream_status(status) != "verify"


# ---------------------------------------------------------------------------
# Canonical Tool Descriptions & JSON Schemas
# ---------------------------------------------------------------------------

TOOL_DESCRIPTIONS: dict[ToolName, str] = {
    "inboxfound_find_work_email": (
        "Find and live-verify a B2B contact's work email address from their name and "
        "company domain via InboxFound. Supports either full 'name' or split 'first_name' + "
        "'last_name'. Costs $0.008 ONLY when status='found' ($0.00 for not_found/unknown/failed), "
        "with inline catch-all profile linkage included."
    ),
    "inboxfound_verify_email": (
        "Live-verify a B2B email address via InboxFound, including catch-all mailbox identity "
        "resolution on Google Workspace, Microsoft 365, and enterprise gateways (Proofpoint, "
        "Barracuda, Mimecast). Costs $0.002 ONLY when definite 'valid' or 'invalid' "
        "($0.00 for unresolved catch_all/unknown/failed)."
    ),
    "inboxfound_rescue_catchall_email": (
        "Catch-All Second-Pass verifier: pass an email and its status from an upstream verifier "
        "(ZeroBounce, MillionVerifier, NeverBounce, BounceVerify, SMTP). Already-decided "
        "'valid'/'invalid' statuses short-circuit locally at $0.00 with zero API calls; only "
        "'catch_all'/'accept_all'/'risky'/'unknown' addresses are verified by InboxFound "
        "($0.002 on definite resolution, $0.00 if still unresolved)."
    ),
    "inboxfound_check_balance": (
        "Free ($0.00) preflight check of your InboxFound prepaid wallet balance, remaining "
        "find/verify estimates, per-lookup rates, API key scopes, and Auto top-up status. "
        "Call this before running multi-lead enrichment to ensure sufficient prepaid funds."
    ),
}

JSON_SCHEMAS: dict[ToolName, dict[str, Any]] = {
    "inboxfound_find_work_email": {
        "type": "object",
        "properties": {
            "domain": {
                "type": "string",
                "description": (
                    "Company domain or website URL (e.g., 'example.com' or 'https://example.com')."
                ),
                "minLength": 1,
            },
            "name": {
                "type": "string",
                "description": (
                    "Person's full name (e.g., 'Rachel Okafor'). Provide either 'name' OR "
                    "both 'first_name' and 'last_name'."
                ),
                "minLength": 1,
            },
            "first_name": {
                "type": "string",
                "description": (
                    "Person's first name (e.g., 'Rachel'). Pair with 'last_name' when 'name' is omitted."
                ),
                "minLength": 1,
            },
            "last_name": {
                "type": "string",
                "description": (
                    "Person's last name (e.g., 'Okafor'). Pair with 'first_name' when 'name' is omitted."
                ),
                "minLength": 1,
            },
        },
        "required": ["domain"],
        "additionalProperties": False,
    },
    "inboxfound_verify_email": {
        "type": "object",
        "properties": {
            "email": {
                "type": "string",
                "format": "email",
                "description": "Email address to live-verify (e.g., 'rachel@example.com').",
                "minLength": 3,
            },
        },
        "required": ["email"],
        "additionalProperties": False,
    },
    "inboxfound_rescue_catchall_email": {
        "type": "object",
        "properties": {
            "email": {
                "type": "string",
                "format": "email",
                "description": (
                    "Email address previously checked by an upstream verifier (e.g., 'rachel@example.com')."
                ),
                "minLength": 3,
            },
            "upstream_status": {
                "type": "string",
                "description": (
                    "Upstream verifier status (e.g., 'catch_all', 'accept_all', 'risky', 'unknown', "
                    "'valid', 'deliverable', 'invalid', 'bounce'). Already-decided valid/invalid "
                    "statuses skip the API locally at $0.00."
                ),
                "minLength": 1,
            },
        },
        "required": ["email", "upstream_status"],
        "additionalProperties": False,
    },
    "inboxfound_check_balance": {
        "type": "object",
        "properties": {},
        "required": [],
        "additionalProperties": False,
    },
}


@dataclass(frozen=True)
class ToolDefinition:
    """Canonical metadata & JSON schema for an InboxFound agent tool."""

    name: ToolName
    description: str
    json_schema: dict[str, Any]
    strict: bool


TOOL_DEFINITIONS: tuple[ToolDefinition, ...] = (
    ToolDefinition(
        name="inboxfound_find_work_email",
        description=TOOL_DESCRIPTIONS["inboxfound_find_work_email"],
        json_schema=JSON_SCHEMAS["inboxfound_find_work_email"],
        strict=False,
    ),
    ToolDefinition(
        name="inboxfound_verify_email",
        description=TOOL_DESCRIPTIONS["inboxfound_verify_email"],
        json_schema=JSON_SCHEMAS["inboxfound_verify_email"],
        strict=True,
    ),
    ToolDefinition(
        name="inboxfound_rescue_catchall_email",
        description=TOOL_DESCRIPTIONS["inboxfound_rescue_catchall_email"],
        json_schema=JSON_SCHEMAS["inboxfound_rescue_catchall_email"],
        strict=True,
    ),
    ToolDefinition(
        name="inboxfound_check_balance",
        description=TOOL_DESCRIPTIONS["inboxfound_check_balance"],
        json_schema=JSON_SCHEMAS["inboxfound_check_balance"],
        strict=True,
    ),
)


# ---------------------------------------------------------------------------
# LLM-Friendly Formatters (support both inboxfound-python dataclasses & dicts)
# ---------------------------------------------------------------------------


def format_find_for_agent(job: Any) -> dict[str, Any]:
    """Format an InboxFound find JobResponse (or dict) into an LLM-friendly payload."""
    result = _get(job, "result")
    email = _get(result, "email")
    status = str(_get(result, "status", default="unknown"))
    reason = _get(result, "reason")
    confidence = _get(result, "confidence")
    mailbox = _get(result, "mailbox")
    provider = _get(result, "provider")
    domain = _get(result, "domain")
    role = bool(_get(result, "role", default=False))
    free = bool(_get(result, "free", default=False))
    disposable = bool(_get(result, "disposable", default=False))

    execution_state = str(_get(job, "execution_state", default="complete"))
    billing = str(_get(job, "billing", default="released"))
    charged_micros = int(_get(job, "charged_micros", default=0))
    charged_usd = _micros_to_usd(charged_micros)
    found = status == "found" and bool(email)
    safe_to_send = found and mailbox == "valid" and not disposable

    if found and email:
        conf_part = f", confidence={confidence}" if confidence else ""
        prov_part = f" on {provider}" if provider else ""
        summary = (
            f"Found work email {email} (mailbox={mailbox or 'unknown'}{conf_part}{prov_part}). "
            f"Charged ${charged_usd:.4f} ({billing})."
        )
    else:
        detail = reason or execution_state
        summary = (
            f"No qualified work email found (status={status}, reason={detail}). "
            f"Charged ${charged_usd:.4f} ({billing})."
        )

    return {
        "ok": True,
        "tool": "inboxfound_find_work_email",
        "job_id": _get(job, "id"),
        "execution_state": execution_state,
        "found": found,
        "email": email,
        "status": status,
        "reason": reason,
        "confidence": confidence,
        "mailbox": mailbox,
        "provider": provider,
        "domain": domain,
        "role": role,
        "free": free,
        "disposable": disposable,
        "safe_to_send": safe_to_send,
        "billing": billing,
        "charged_micros": charged_micros,
        "charged_usd": charged_usd,
        "summary": summary,
    }


def format_verify_for_agent(
    response: Any,
    *,
    tool_name: Literal["inboxfound_verify_email", "inboxfound_rescue_catchall_email"] = "inboxfound_verify_email",
    upstream_status: str | None = None,
) -> dict[str, Any]:
    """Format an InboxFound verify JobResponse (or skipped response / dict) for an LLM."""
    skipped_upstream = bool(_get(response, "skipped_upstream", default=False))
    raw_upstream = _get(response, "upstream_status") or upstream_status
    result = _get(response, "result")

    if skipped_upstream:
        email = _get(result, "email") or _get(response, "email")
        classification = classify_upstream_status(raw_upstream)
        decided_status = (
            _get(result, "status")
            or (
                "valid"
                if classification == "valid"
                else "invalid"
                if classification == "invalid"
                else normalize_upstream_status(raw_upstream) or "decided"
            )
        )
        domain = (
            _get(result, "domain")
            or (email.split("@", 1)[1].strip().lower() if isinstance(email, str) and "@" in email else None)
        )
        is_disposable = normalize_upstream_status(raw_upstream) == "disposable"
        return {
            "ok": True,
            "tool": tool_name,
            "job_id": None,
            "execution_state": "complete",
            "email": email,
            "status": str(decided_status),
            "reason": "upstream_decided",
            "provider": None,
            "domain": domain,
            "catch_all": False,
            "catch_all_resolved": False,
            "role": False,
            "free": False,
            "disposable": is_disposable,
            "retryable": False,
            "checked_at": None,
            "safe_to_send": str(decided_status) == "valid" and not is_disposable,
            "skipped_upstream": True,
            "upstream_status": raw_upstream,
            "billing": "skipped_local",
            "charged_micros": 0,
            "charged_usd": 0.0,
            "summary": (
                f"Skipped InboxFound API call ($0.00): upstream verifier already decided "
                f"'{raw_upstream}' for {email}."
            ),
        }

    email = _get(result, "email") or _get(response, "email")
    status = str(_get(result, "status", default="unknown"))
    reason = _get(result, "reason")
    provider = _get(result, "provider")
    domain = _get(result, "domain")
    catch_all = _get(result, "catch_all")
    role = bool(_get(result, "role", default=False))
    free = bool(_get(result, "free", default=False))
    disposable = bool(_get(result, "disposable", default=False))
    retryable = bool(_get(result, "retryable", default=False))
    checked_at = _get(result, "checked_at")

    execution_state = str(_get(response, "execution_state", default="complete"))
    raw_billing = _get(response, "billing", default="released")
    billing = (
        str(raw_billing.get("status", "released"))
        if isinstance(raw_billing, Mapping)
        else str(raw_billing)
    )
    charged_micros = int(_get(response, "charged_micros", default=0))
    charged_usd = _micros_to_usd(charged_micros)

    safe_to_send = status == "valid" and not disposable
    catch_all_resolved = status == "valid" and (reason == "profile_linked" or catch_all is True)

    if status == "valid":
        prov_part = f" on {provider}" if provider else ""
        detail = (
            f"catch-all resolved via {reason or 'profile_linked'}{prov_part}"
            if catch_all_resolved
            else f"{reason or 'recipient_accepted'}{prov_part}"
        )
        summary = (
            f"Verified {email or 'email'} as valid ({detail}). Safe to send. "
            f"Charged ${charged_usd:.4f} ({billing})."
        )
    elif status == "invalid":
        summary = (
            f"Verified {email or 'email'} as invalid ({reason or 'recipient_rejected'}). "
            f"Do not send. Charged ${charged_usd:.4f} ({billing})."
        )
    else:
        summary = (
            f"Verification unresolved ({status}, reason={reason or execution_state}) for "
            f"{email or 'email'}. Charged ${charged_usd:.4f} ({billing})."
        )

    return {
        "ok": True,
        "tool": tool_name,
        "job_id": _get(response, "id"),
        "execution_state": execution_state,
        "email": email,
        "status": status,
        "reason": reason,
        "provider": provider,
        "domain": domain,
        "catch_all": catch_all,
        "catch_all_resolved": catch_all_resolved,
        "role": role,
        "free": free,
        "disposable": disposable,
        "retryable": retryable,
        "checked_at": checked_at,
        "safe_to_send": safe_to_send,
        "skipped_upstream": False,
        "upstream_status": raw_upstream,
        "billing": billing,
        "charged_micros": charged_micros,
        "charged_usd": charged_usd,
        "summary": summary,
    }


def format_account_for_agent(
    account: Any,
    *,
    low_balance_threshold_usd: float = DEFAULT_LOW_BALANCE_THRESHOLD_USD,
) -> dict[str, Any]:
    """Format an InboxFound AccountInfo (or dict) into an LLM-friendly wallet preflight payload."""
    available_micros = int(_get(account, "available_micros", "availableMicros", default=0))
    purchased_micros = int(_get(account, "purchased_micros", "purchasedMicros", default=0))
    reserved_micros = int(_get(account, "reserved_micros", "reservedMicros", default=0))
    currency = str(_get(account, "currency", default="USD"))
    account_id = str(_get(account, "id", default=""))
    auto_top_up = bool(_get(account, "auto_top_up_enabled", "autoTopUpEnabled", default=False))
    checked_at = str(_get(account, "checked_at", "checkedAt", default=""))
    raw_scopes = _get(account, "scopes", default=[])
    scopes = [str(s) for s in raw_scopes] if isinstance(raw_scopes, (list, tuple)) else []

    estimates = _get(account, "estimates", default={})
    est_finds = int(_get(estimates, "finds", default=0))
    est_verifies = int(_get(estimates, "verifies", default=0))

    rates = _get(account, "rates", default={})
    find_micros = int(_get(rates, "find_micros", "findMicros", default=8000))
    verify_micros = int(_get(rates, "verify_micros", "verifyMicros", default=2000))
    find_charging_enabled = bool(
        _get(rates, "find_charging_enabled", "findChargingEnabled", default=True)
    )

    available_usd = _micros_to_usd(available_micros)
    purchased_usd = _micros_to_usd(purchased_micros)
    reserved_usd = _micros_to_usd(reserved_micros)
    find_usd = _micros_to_usd(find_micros)
    verify_usd = _micros_to_usd(verify_micros)

    can_afford_find = (not find_charging_enabled) or (available_micros >= find_micros)
    can_afford_verify = available_micros >= verify_micros
    low_balance_warning = available_usd < low_balance_threshold_usd

    summary = (
        f"Available balance: ${available_usd:.2f} {currency} "
        f"(~{est_finds} finds or ~{est_verifies} verifies remaining; "
        f"auto top-up {'enabled' if auto_top_up else 'off'})."
    )
    if low_balance_warning:
        summary += f" Warning: balance is below ${low_balance_threshold_usd:.2f}."

    return {
        "ok": True,
        "tool": "inboxfound_check_balance",
        "account_id": account_id,
        "currency": currency,
        "available_usd": available_usd,
        "available_micros": available_micros,
        "purchased_usd": purchased_usd,
        "reserved_usd": reserved_usd,
        "estimated_finds_remaining": est_finds,
        "estimated_verifies_remaining": est_verifies,
        "rates_usd": {
            "find": find_usd,
            "verify": verify_usd,
            "find_charging_enabled": find_charging_enabled,
        },
        "scopes": scopes,
        "auto_top_up_enabled": auto_top_up,
        "low_balance_warning": low_balance_warning,
        "can_afford_find": can_afford_find,
        "can_afford_verify": can_afford_verify,
        "checked_at": checked_at,
        "summary": summary,
    }


class _LocalValidationError(ValueError):
    """Internal validation exception translated into an LLM-safe validation payload."""


def format_error_for_agent(tool_name: str, error: Exception) -> dict[str, Any]:
    """Convert any SDK or validation exception into a non-throwing, LLM-actionable dict."""
    if isinstance(error, _LocalValidationError):
        return {
            "ok": False,
            "tool": tool_name,
            "error_code": "validation_error",
            "message": _redact_secrets(str(error)),
            "http_status": 400,
            "request_id": None,
            "retryable": False,
            "retry_after_seconds": None,
            "guidance": "Fix the invalid input arguments and retry the tool call.",
        }

    status_code = getattr(error, "status_code", None)
    if status_code is None:
        status_code = getattr(error, "status", None)
    status_int = int(status_code) if isinstance(status_code, int) else None

    cls_name = type(error).__name__
    raw_code = getattr(error, "code", None)
    if isinstance(raw_code, str) and raw_code:
        code = raw_code
    elif cls_name == "InsufficientBalanceError":
        code = "insufficient_balance"
    elif cls_name == "AuthenticationError":
        code = "authentication_error"
    elif cls_name == "RateLimitError":
        code = "rate_limited"
    elif cls_name in ("TimeoutError", "InboxFoundTimeoutError"):
        code = "timeout"
    elif cls_name == "ValidationError":
        code = "validation_error"
    else:
        code = "tool_execution_error"

    request_id = getattr(error, "request_id", None)
    if not isinstance(request_id, str):
        request_id = None

    retry_after = getattr(error, "retry_after", None)
    retry_after_sec: float | None = (
        round(float(retry_after), 2) if isinstance(retry_after, (int, float)) else None
    )

    message = _redact_secrets(str(error) or "Unexpected error while calling InboxFound.")

    if status_int == 402 or code == "insufficient_balance":
        return {
            "ok": False,
            "tool": tool_name,
            "error_code": "insufficient_balance",
            "message": message,
            "http_status": status_int or 402,
            "request_id": request_id,
            "retryable": False,
            "retry_after_seconds": None,
            "guidance": (
                "Stop issuing paid lookups and inform the user that the InboxFound prepaid "
                "wallet needs top-up. You can call inboxfound_check_balance ($0.00) to inspect "
                "remaining funds."
            ),
        }

    if status_int in (401, 403) or code == "authentication_error":
        return {
            "ok": False,
            "tool": tool_name,
            "error_code": "authentication_error",
            "message": message,
            "http_status": status_int or 401,
            "request_id": request_id,
            "retryable": False,
            "retry_after_seconds": None,
            "guidance": (
                "API key is missing, invalid, or lacks the required scope ('find' or 'verify'). "
                "Ask the user to check INBOXFOUND_API_KEY."
            ),
        }

    if status_int == 429 or code == "rate_limited":
        guidance = (
            f"Rate limit hit; wait {retry_after_sec}s before retrying."
            if retry_after_sec is not None
            else "Rate limit hit; pause briefly and retry."
        )
        return {
            "ok": False,
            "tool": tool_name,
            "error_code": "rate_limited",
            "message": message,
            "http_status": status_int or 429,
            "request_id": request_id,
            "retryable": True,
            "retry_after_seconds": retry_after_sec,
            "guidance": guidance,
        }

    if status_int == 408 or code in ("timeout", "poll_timeout"):
        return {
            "ok": False,
            "tool": tool_name,
            "error_code": "timeout",
            "message": message,
            "http_status": status_int or 408,
            "request_id": request_id,
            "retryable": True,
            "retry_after_seconds": None,
            "guidance": (
                "The live mail-server verification timed out. You may safely retry — "
                "unresolved jobs are released at $0.00."
            ),
        }

    if status_int is not None and status_int >= 500:
        return {
            "ok": False,
            "tool": tool_name,
            "error_code": code,
            "message": message,
            "http_status": status_int,
            "request_id": request_id,
            "retryable": True,
            "retry_after_seconds": None,
            "guidance": (
                "Temporary server error at InboxFound. Retry shortly; unresolved requests "
                "are not billed."
            ),
        }

    return {
        "ok": False,
        "tool": tool_name,
        "error_code": code,
        "message": message,
        "http_status": status_int,
        "request_id": request_id,
        "retryable": False,
        "retry_after_seconds": retry_after_sec,
        "guidance": "Review the error message and input arguments before retrying.",
    }


# ---------------------------------------------------------------------------
# Shared Safe Executors
# ---------------------------------------------------------------------------


def _validate_email(value: Any) -> str:
    if not isinstance(value, str) or not _EMAIL_RE.match(value.strip()):
        raise _LocalValidationError(
            "Provide a valid email address (e.g., 'rachel@example.com')."
        )
    return value.strip()


def _call_verify_compatible(
    client: Any,
    email: str,
    *,
    upstream_status: str | None = None,
    only_catch_all_or_risky: bool = False,
) -> Any:
    """Invoke `client.verify(...)`, forwarding second-pass kwargs when accepted."""
    verify_fn = client.verify
    try:
        sig = inspect.signature(verify_fn)
        params = sig.parameters
        has_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
        kwargs: dict[str, Any] = {}
        if upstream_status is not None and (has_varkw or "upstream_status" in params):
            kwargs["upstream_status"] = upstream_status
        if only_catch_all_or_risky and (has_varkw or "only_catch_all_or_risky" in params):
            kwargs["only_catch_all_or_risky"] = True
        return verify_fn(email, **kwargs)
    except (TypeError, ValueError):
        return verify_fn(email)


def execute_find_work_email(
    client: Any,
    *,
    domain: str,
    name: str | None = None,
    first_name: str | None = None,
    last_name: str | None = None,
    throw_on_error: bool = False,
) -> dict[str, Any]:
    """Execute `inboxfound_find_work_email` with strict validation and LLM-safe formatting."""
    try:
        if not isinstance(domain, str) or not domain.strip():
            raise _LocalValidationError("domain is required (e.g., 'example.com').")
        clean_domain = domain.strip()
        clean_name = name.strip() if isinstance(name, str) and name.strip() else None
        clean_first = (
            first_name.strip() if isinstance(first_name, str) and first_name.strip() else None
        )
        clean_last = (
            last_name.strip() if isinstance(last_name, str) and last_name.strip() else None
        )

        if clean_name and (clean_first or clean_last):
            raise _LocalValidationError(
                "Provide either 'name' OR both 'first_name' and 'last_name', not both."
            )
        if clean_name:
            job = client.find(clean_domain, name=clean_name)
        elif clean_first and clean_last:
            job = client.find(clean_domain, first_name=clean_first, last_name=clean_last)
        else:
            raise _LocalValidationError(
                "Provide either 'name' or both 'first_name' and 'last_name'."
            )
        return format_find_for_agent(job)
    except Exception as exc:
        if throw_on_error:
            raise
        return format_error_for_agent("inboxfound_find_work_email", exc)


def execute_verify_email(
    client: Any,
    *,
    email: str,
    throw_on_error: bool = False,
) -> dict[str, Any]:
    """Execute `inboxfound_verify_email` with strict validation and LLM-safe formatting."""
    try:
        clean_email = _validate_email(email)
        response = client.verify(clean_email)
        return format_verify_for_agent(response, tool_name="inboxfound_verify_email")
    except Exception as exc:
        if throw_on_error:
            raise
        return format_error_for_agent("inboxfound_verify_email", exc)


def execute_rescue_catchall_email(
    client: Any,
    *,
    email: str,
    upstream_status: str,
    throw_on_error: bool = False,
) -> dict[str, Any]:
    """Execute `inboxfound_rescue_catchall_email` with built-in $0.00 local short-circuit."""
    try:
        clean_email = _validate_email(email)
        if not isinstance(upstream_status, str) or not upstream_status.strip():
            raise _LocalValidationError(
                "upstream_status is required (e.g., 'catch_all', 'accept_all', 'risky', "
                "'unknown', 'valid', 'invalid')."
            )
        clean_status = upstream_status.strip()

        # Built-in $0.00 Catch-All Second-Pass local short-circuit:
        # never calls client.verify for already-decided upstream statuses.
        if should_skip_upstream_status(clean_status):
            return format_verify_for_agent(
                {
                    "id": None,
                    "operation": "verify",
                    "execution_state": "complete",
                    "skipped_upstream": True,
                    "upstream_status": clean_status,
                    "email": clean_email,
                    "billing": "skipped_local",
                    "charged_micros": 0,
                    "rate_micros": 0,
                    "result": None,
                },
                tool_name="inboxfound_rescue_catchall_email",
                upstream_status=clean_status,
            )

        response = _call_verify_compatible(
            client,
            clean_email,
            upstream_status=clean_status,
            only_catch_all_or_risky=True,
        )
        return format_verify_for_agent(
            response,
            tool_name="inboxfound_rescue_catchall_email",
            upstream_status=clean_status,
        )
    except Exception as exc:
        if throw_on_error:
            raise
        return format_error_for_agent("inboxfound_rescue_catchall_email", exc)


def execute_check_balance(
    client: Any,
    *,
    low_balance_threshold_usd: float = DEFAULT_LOW_BALANCE_THRESHOLD_USD,
    throw_on_error: bool = False,
) -> dict[str, Any]:
    """Execute `inboxfound_check_balance` ($0.00 preflight wallet check)."""
    try:
        account = client.account()
        return format_account_for_agent(
            account,
            low_balance_threshold_usd=low_balance_threshold_usd,
        )
    except Exception as exc:
        if throw_on_error:
            raise
        return format_error_for_agent("inboxfound_check_balance", exc)


def parse_raw_arguments(raw_args: Any) -> dict[str, Any]:
    """Parse JSON string or mapping arguments into a plain dict."""
    if raw_args is None:
        return {}
    if isinstance(raw_args, str):
        stripped = raw_args.strip()
        if not stripped:
            return {}
        parsed = json.loads(stripped)
        if not isinstance(parsed, dict):
            raise _LocalValidationError("Tool arguments JSON must decode to an object.")
        return parsed
    if isinstance(raw_args, Mapping):
        return dict(raw_args)
    raise _LocalValidationError("Tool arguments must be a JSON string or dict.")


def execute_tool(
    client: Any,
    name: str,
    arguments: Any = None,
    *,
    low_balance_threshold_usd: float = DEFAULT_LOW_BALANCE_THRESHOLD_USD,
    throw_on_error: bool = False,
) -> dict[str, Any]:
    """Dispatch any InboxFound tool call by name and raw arguments (dict or JSON string)."""
    try:
        args = parse_raw_arguments(arguments)
    except json.JSONDecodeError as exc:
        if throw_on_error:
            raise
        return {
            "ok": False,
            "tool": name,
            "error_code": "invalid_json_arguments",
            "message": f"Failed to parse tool arguments as JSON: {exc}",
            "http_status": 400,
            "request_id": None,
            "retryable": False,
            "retry_after_seconds": None,
            "guidance": "Pass a valid JSON object matching the tool parameter schema.",
        }
    except Exception as exc:
        if throw_on_error:
            raise
        return format_error_for_agent(name, exc)

    if name == "inboxfound_find_work_email":
        return execute_find_work_email(
            client,
            domain=args.get("domain", ""),
            name=args.get("name"),
            first_name=args.get("first_name"),
            last_name=args.get("last_name"),
            throw_on_error=throw_on_error,
        )
    if name == "inboxfound_verify_email":
        return execute_verify_email(
            client,
            email=args.get("email", ""),
            throw_on_error=throw_on_error,
        )
    if name == "inboxfound_rescue_catchall_email":
        return execute_rescue_catchall_email(
            client,
            email=args.get("email", ""),
            upstream_status=args.get("upstream_status", ""),
            throw_on_error=throw_on_error,
        )
    if name == "inboxfound_check_balance":
        return execute_check_balance(
            client,
            low_balance_threshold_usd=low_balance_threshold_usd,
            throw_on_error=throw_on_error,
        )

    err = {
        "ok": False,
        "tool": name,
        "error_code": "unknown_tool",
        "message": f"Unknown InboxFound tool: '{name}'.",
        "http_status": 404,
        "request_id": None,
        "retryable": False,
        "retry_after_seconds": None,
        "guidance": (
            "Use one of: inboxfound_find_work_email, inboxfound_verify_email, "
            "inboxfound_rescue_catchall_email, inboxfound_check_balance."
        ),
    }
    if throw_on_error:
        raise ValueError(err["message"])
    return err


def execute_tool_json(
    client: Any,
    name: str,
    arguments: Any = None,
    *,
    low_balance_threshold_usd: float = DEFAULT_LOW_BALANCE_THRESHOLD_USD,
    throw_on_error: bool = False,
) -> str:
    """Execute an InboxFound tool and return a compact JSON string for the LLM."""
    result = execute_tool(
        client,
        name,
        arguments,
        low_balance_threshold_usd=low_balance_threshold_usd,
        throw_on_error=throw_on_error,
    )
    return json.dumps(result, separators=(",", ":"))
