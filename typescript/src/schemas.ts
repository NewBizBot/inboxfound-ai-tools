import { z } from "zod";
import {
  type AccountResponse,
  type AgentAccountOutput,
  type AgentFindOutput,
  type AgentToolErrorPayload,
  type AgentToolResult,
  type AgentVerifyOutput,
  type FindInput,
  type FindJob,
  type InboxFoundErrorLike,
  type InboxFoundLike,
  type InboxFoundToolName,
  type InboxFoundToolOptions,
  type JsonSchemaObject,
  type VerifyResponse,
  isSkippedVerifyResponse,
} from "./types.js";

const MICROS_PER_USD = 1_000_000;
const DEFAULT_LOW_BALANCE_THRESHOLD_USD = 1.0;

function microsToUsd(micros: number): number {
  return Number((micros / MICROS_PER_USD).toFixed(6));
}

function redactSecrets(text: string): string {
  return text
    .replace(/\bBearer\s+[A-Za-z0-9._-]+\b/gi, "Bearer [REDACTED]")
    .replace(/\bak_[A-Za-z0-9_-]{8,}\b/g, "ak_[REDACTED]");
}

/**
 * Upstream verifier statuses that represent already-decided deliverable addresses
 * (short-circuit locally at $0.00 during Catch-All Second-Pass).
 */
export const UPSTREAM_DECIDED_VALID = new Set<string>([
  "valid",
  "deliverable",
  "ok",
  "safe",
  "safe_to_send",
  "verified",
  "good",
  "passed",
]);

/**
 * Upstream verifier statuses that represent already-decided undeliverable addresses
 * (short-circuit locally at $0.00 during Catch-All Second-Pass).
 */
export const UPSTREAM_DECIDED_INVALID = new Set<string>([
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
]);

/**
 * Normalized upstream verifier statuses that warrant a Catch-All Second-Pass
 * lookup on InboxFound.
 */
export const CATCH_ALL_OR_RISKY_STATUSES = new Set<string>([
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
]);

export function normalizeUpstreamStatus(status: string): string {
  return status
    .trim()
    .toLowerCase()
    .replace(/[\s\-/]+/g, "_")
    .replace(/[^a-z0-9_]+/g, "")
    .replace(/_+/g, "_")
    .replace(/^_|_$/g, "");
}

export function isCatchAllOrRiskyStatus(status: string): boolean {
  const normalized = normalizeUpstreamStatus(status);
  return normalized.length > 0 && CATCH_ALL_OR_RISKY_STATUSES.has(normalized);
}

export type UpstreamClassification = "valid" | "invalid" | "verify" | "other_decided";

export function classifyUpstreamStatus(status: string | null | undefined): UpstreamClassification {
  if (typeof status !== "string") {
    return "verify";
  }
  const normalized = normalizeUpstreamStatus(status);
  if (normalized.length === 0) {
    return "verify";
  }
  if (CATCH_ALL_OR_RISKY_STATUSES.has(normalized)) {
    return "verify";
  }
  if (UPSTREAM_DECIDED_VALID.has(normalized)) {
    return "valid";
  }
  if (UPSTREAM_DECIDED_INVALID.has(normalized)) {
    return "invalid";
  }
  return "other_decided";
}

export function shouldSkipUpstreamStatus(status: string | null | undefined): boolean {
  return classifyUpstreamStatus(status) !== "verify";
}

// ---------------------------------------------------------------------------
// Canonical Zod Schemas (plain ZodObject instances for max framework compat)
// ---------------------------------------------------------------------------

export const FindWorkEmailInputSchema = z.object({
  domain: z
    .string()
    .trim()
    .min(1, "Company domain is required (e.g. 'example.com').")
    .describe(
      "Company domain or website URL (e.g., 'example.com' or 'https://example.com').",
    ),
  name: z
    .string()
    .trim()
    .min(1)
    .optional()
    .describe(
      "Person's full name (e.g., 'Rachel Okafor'). Provide either 'name' OR both 'first_name' and 'last_name'.",
    ),
  first_name: z
    .string()
    .trim()
    .min(1)
    .optional()
    .describe(
      "Person's first name (e.g., 'Rachel'). Must be paired with 'last_name' when 'name' is omitted.",
    ),
  last_name: z
    .string()
    .trim()
    .min(1)
    .optional()
    .describe(
      "Person's last name (e.g., 'Okafor'). Must be paired with 'first_name' when 'name' is omitted.",
    ),
});

export type FindWorkEmailInput = z.infer<typeof FindWorkEmailInputSchema>;

export const VerifyEmailInputSchema = z.object({
  email: z
    .string()
    .trim()
    .email("Provide a valid email address (e.g. 'rachel@example.com').")
    .describe("Email address to live-verify (e.g., 'rachel@example.com')."),
});

export type VerifyEmailInput = z.infer<typeof VerifyEmailInputSchema>;

export const RescueCatchAllInputSchema = z.object({
  email: z
    .string()
    .trim()
    .email("Provide a valid email address (e.g. 'rachel@example.com').")
    .describe(
      "Email address previously checked by an upstream verifier (e.g., 'rachel@example.com').",
    ),
  upstream_status: z
    .string()
    .trim()
    .min(1, "upstream_status is required (e.g. 'catch_all', 'accept_all', 'risky', 'unknown', 'valid', 'invalid').")
    .describe(
      "Status returned by the previous email verifier (e.g., 'catch_all', 'accept_all', 'risky', 'unknown', 'valid', 'deliverable', 'invalid', 'bounce'). Already-decided 'valid'/'invalid' statuses short-circuit locally at $0.00.",
    ),
});

export type RescueCatchAllInput = z.infer<typeof RescueCatchAllInputSchema>;

export const CheckBalanceInputSchema = z.object({});

export type CheckBalanceInput = z.infer<typeof CheckBalanceInputSchema>;

// ---------------------------------------------------------------------------
// Canonical Descriptions & JSON Schemas
// ---------------------------------------------------------------------------

export const TOOL_DESCRIPTIONS: Record<InboxFoundToolName, string> = {
  inboxfound_find_work_email:
    "Find and live-verify a B2B contact's work email address from their name and company domain via InboxFound. Supports either full 'name' or split 'first_name' + 'last_name'. Costs $0.008 ONLY when status='found' ($0.00 for not_found/unknown/failed), with inline catch-all profile linkage included.",
  inboxfound_verify_email:
    "Live-verify a B2B email address via InboxFound, including catch-all mailbox identity resolution on Google Workspace, Microsoft 365, and enterprise gateways (Proofpoint, Barracuda, Mimecast). Costs $0.002 ONLY when definite 'valid' or 'invalid' ($0.00 for unresolved catch_all/unknown/failed).",
  inboxfound_rescue_catchall_email:
    "Catch-All Second-Pass verifier: pass an email and its status from an upstream verifier (ZeroBounce, MillionVerifier, NeverBounce, BounceVerify, SMTP). Already-decided 'valid'/'invalid' statuses short-circuit locally at $0.00 with zero API calls; only 'catch_all'/'accept_all'/'risky'/'unknown' addresses are verified by InboxFound ($0.002 on definite resolution, $0.00 if still unresolved).",
  inboxfound_check_balance:
    "Free ($0.00) preflight check of your InboxFound prepaid wallet balance, remaining find/verify estimates, per-lookup rates, API key scopes, and Auto top-up status. Call this before running multi-lead enrichment to ensure sufficient prepaid funds.",
};

export const JSON_SCHEMAS: Record<InboxFoundToolName, JsonSchemaObject> = {
  inboxfound_find_work_email: {
    type: "object",
    properties: {
      domain: {
        type: "string",
        description:
          "Company domain or website URL (e.g., 'example.com' or 'https://example.com').",
        minLength: 1,
      },
      name: {
        type: "string",
        description:
          "Person's full name (e.g., 'Rachel Okafor'). Provide either 'name' OR both 'first_name' and 'last_name'.",
        minLength: 1,
      },
      first_name: {
        type: "string",
        description:
          "Person's first name (e.g., 'Rachel'). Pair with 'last_name' when 'name' is omitted.",
        minLength: 1,
      },
      last_name: {
        type: "string",
        description:
          "Person's last name (e.g., 'Okafor'). Pair with 'first_name' when 'name' is omitted.",
        minLength: 1,
      },
    },
    required: ["domain"],
    additionalProperties: false,
  },
  inboxfound_verify_email: {
    type: "object",
    properties: {
      email: {
        type: "string",
        format: "email",
        description: "Email address to live-verify (e.g., 'rachel@example.com').",
        minLength: 3,
      },
    },
    required: ["email"],
    additionalProperties: false,
  },
  inboxfound_rescue_catchall_email: {
    type: "object",
    properties: {
      email: {
        type: "string",
        format: "email",
        description:
          "Email address previously checked by an upstream verifier (e.g., 'rachel@example.com').",
        minLength: 3,
      },
      upstream_status: {
        type: "string",
        description:
          "Upstream verifier status (e.g., 'catch_all', 'accept_all', 'risky', 'unknown', 'valid', 'deliverable', 'invalid', 'bounce'). Already-decided valid/invalid statuses skip the API locally at $0.00.",
        minLength: 1,
      },
    },
    required: ["email", "upstream_status"],
    additionalProperties: false,
  },
  inboxfound_check_balance: {
    type: "object",
    properties: {},
    required: [],
    additionalProperties: false,
  },
};

export interface InboxFoundToolDefinition {
  name: InboxFoundToolName;
  description: string;
  zodSchema: z.AnyZodObject;
  jsonSchema: JsonSchemaObject;
  /**
   * Whether the JSON schema satisfies OpenAI strict structured function-calling mode
   * (every property listed in `required` + `additionalProperties: false`).
   */
  strict: boolean;
}

export const TOOL_DEFINITIONS: readonly InboxFoundToolDefinition[] = [
  {
    name: "inboxfound_find_work_email",
    description: TOOL_DESCRIPTIONS.inboxfound_find_work_email,
    zodSchema: FindWorkEmailInputSchema,
    jsonSchema: JSON_SCHEMAS.inboxfound_find_work_email,
    strict: false,
  },
  {
    name: "inboxfound_verify_email",
    description: TOOL_DESCRIPTIONS.inboxfound_verify_email,
    zodSchema: VerifyEmailInputSchema,
    jsonSchema: JSON_SCHEMAS.inboxfound_verify_email,
    strict: true,
  },
  {
    name: "inboxfound_rescue_catchall_email",
    description: TOOL_DESCRIPTIONS.inboxfound_rescue_catchall_email,
    zodSchema: RescueCatchAllInputSchema,
    jsonSchema: JSON_SCHEMAS.inboxfound_rescue_catchall_email,
    strict: true,
  },
  {
    name: "inboxfound_check_balance",
    description: TOOL_DESCRIPTIONS.inboxfound_check_balance,
    zodSchema: CheckBalanceInputSchema,
    jsonSchema: JSON_SCHEMAS.inboxfound_check_balance,
    strict: true,
  },
] as const;

// ---------------------------------------------------------------------------
// LLM-Safe Response Formatters
// ---------------------------------------------------------------------------

export function formatFindForAgent(job: FindJob): AgentFindOutput {
  const result = job.result;
  const email = result?.email ?? null;
  const status = result?.status ?? "unknown";
  const found = status === "found" && email !== null;
  const mailbox = result?.mailbox ?? null;
  const disposable = result?.disposable ?? false;
  const safeToSend = found && mailbox === "valid" && !disposable;
  const chargedUsd = microsToUsd(job.charged_micros);

  let summary: string;
  if (found && email) {
    const conf = result?.confidence ? `, confidence=${result.confidence}` : "";
    const prov = result?.provider ? ` on ${result.provider}` : "";
    summary = `Found work email ${email} (mailbox=${mailbox ?? "unknown"}${conf}${prov}). Charged $${chargedUsd.toFixed(4)} (${job.billing}).`;
  } else {
    const reason = result?.reason ?? job.execution_state;
    summary = `No qualified work email found (status=${status}, reason=${reason}). Charged $${chargedUsd.toFixed(4)} (${job.billing}).`;
  }

  return {
    ok: true,
    tool: "inboxfound_find_work_email",
    job_id: job.id,
    execution_state: job.execution_state,
    found,
    email,
    status,
    reason: result?.reason ?? null,
    confidence: result?.confidence ?? null,
    mailbox,
    provider: result?.provider ?? null,
    domain: result?.domain ?? null,
    role: result?.role ?? false,
    free: result?.free ?? false,
    disposable,
    safe_to_send: safeToSend,
    billing: job.billing,
    charged_micros: job.charged_micros,
    charged_usd: chargedUsd,
    summary,
  };
}

export function formatVerifyForAgent(
  response: VerifyResponse,
  options: {
    toolName?: "inboxfound_verify_email" | "inboxfound_rescue_catchall_email";
    upstreamStatus?: string | null;
  } = {},
): AgentVerifyOutput {
  const toolName = options.toolName ?? "inboxfound_verify_email";

  if (isSkippedVerifyResponse(response)) {
    const classification = classifyUpstreamStatus(response.upstream_status);
    const decidedStatus =
      classification === "valid"
        ? "valid"
        : classification === "invalid"
          ? "invalid"
          : normalizeUpstreamStatus(response.upstream_status) || "decided";
    const domain = response.email.includes("@")
      ? response.email.split("@")[1]?.trim().toLowerCase() ?? null
      : null;
    const isDisposable =
      normalizeUpstreamStatus(response.upstream_status) === "disposable";

    return {
      ok: true,
      tool: toolName,
      job_id: null,
      execution_state: "complete",
      email: response.email,
      status: decidedStatus,
      reason: "upstream_decided",
      provider: null,
      domain,
      catch_all: false,
      catch_all_resolved: false,
      role: false,
      free: false,
      disposable: isDisposable,
      retryable: false,
      checked_at: null,
      safe_to_send: decidedStatus === "valid" && !isDisposable,
      skipped_upstream: true,
      upstream_status: response.upstream_status,
      billing: "skipped_local",
      charged_micros: 0,
      charged_usd: 0,
      summary: `Skipped InboxFound API call ($0.00): upstream verifier already decided '${response.upstream_status}' for ${response.email}.`,
    };
  }

  const result = response.result;
  const email = result?.email ?? null;
  const status = result?.status ?? "unknown";
  const reason = result?.reason ?? null;
  const catchAll = result?.catch_all ?? null;
  const disposable = result?.disposable ?? false;
  const safeToSend = status === "valid" && !disposable;
  const catchAllResolved =
    status === "valid" && (reason === "profile_linked" || catchAll === true);
  const chargedUsd = microsToUsd(response.charged_micros);

  let summary: string;
  if (status === "valid") {
    const prov = result?.provider ? ` on ${result.provider}` : "";
    const detail = catchAllResolved
      ? `catch-all resolved via ${reason ?? "profile_linked"}${prov}`
      : `${reason ?? "recipient_accepted"}${prov}`;
    summary = `Verified ${email ?? "email"} as valid (${detail}). Safe to send. Charged $${chargedUsd.toFixed(4)} (${response.billing}).`;
  } else if (status === "invalid") {
    summary = `Verified ${email ?? "email"} as invalid (${reason ?? "recipient_rejected"}). Do not send. Charged $${chargedUsd.toFixed(4)} (${response.billing}).`;
  } else {
    summary = `Verification unresolved (${status}, reason=${reason ?? response.execution_state}) for ${email ?? "email"}. Charged $${chargedUsd.toFixed(4)} (${response.billing}).`;
  }

  return {
    ok: true,
    tool: toolName,
    job_id: response.id,
    execution_state: response.execution_state,
    email,
    status,
    reason,
    provider: result?.provider ?? null,
    domain: result?.domain ?? null,
    catch_all: catchAll,
    catch_all_resolved: catchAllResolved,
    role: result?.role ?? false,
    free: result?.free ?? false,
    disposable,
    retryable: result?.retryable ?? false,
    checked_at: result?.checked_at ?? null,
    safe_to_send: safeToSend,
    skipped_upstream: false,
    upstream_status: options.upstreamStatus ?? null,
    billing: response.billing,
    charged_micros: response.charged_micros,
    charged_usd: chargedUsd,
    summary,
  };
}

export function formatAccountForAgent(
  account: AccountResponse,
  options: { lowBalanceThresholdUsd?: number } = {},
): AgentAccountOutput {
  const threshold =
    options.lowBalanceThresholdUsd ?? DEFAULT_LOW_BALANCE_THRESHOLD_USD;
  const availableUsd = microsToUsd(account.availableMicros);
  const purchasedUsd = microsToUsd(account.purchasedMicros);
  const reservedUsd = microsToUsd(account.reservedMicros);
  const findUsd = microsToUsd(account.rates.findMicros);
  const verifyUsd = microsToUsd(account.rates.verifyMicros);
  const canAffordFind =
    !account.rates.findChargingEnabled ||
    account.availableMicros >= account.rates.findMicros;
  const canAffordVerify = account.availableMicros >= account.rates.verifyMicros;
  const lowBalanceWarning = availableUsd < threshold;

  const summary =
    `Available balance: $${availableUsd.toFixed(2)} ${account.currency} ` +
    `(~${account.estimates.finds} finds or ~${account.estimates.verifies} verifies remaining; ` +
    `auto top-up ${account.autoTopUpEnabled ? "enabled" : "off"}).` +
    (lowBalanceWarning
      ? ` Warning: balance is below $${threshold.toFixed(2)}.`
      : "");

  return {
    ok: true,
    tool: "inboxfound_check_balance",
    account_id: account.id,
    currency: account.currency,
    available_usd: availableUsd,
    available_micros: account.availableMicros,
    purchased_usd: purchasedUsd,
    reserved_usd: reservedUsd,
    estimated_finds_remaining: account.estimates.finds,
    estimated_verifies_remaining: account.estimates.verifies,
    rates_usd: {
      find: findUsd,
      verify: verifyUsd,
      find_charging_enabled: account.rates.findChargingEnabled,
    },
    scopes: [...account.scopes],
    auto_top_up_enabled: account.autoTopUpEnabled,
    low_balance_warning: lowBalanceWarning,
    can_afford_find: canAffordFind,
    can_afford_verify: canAffordVerify,
    checked_at: account.checkedAt,
    summary,
  };
}

export function formatErrorForAgent(
  toolName: string,
  error: unknown,
): AgentToolErrorPayload {
  if (error instanceof z.ZodError) {
    const details = error.issues
      .map((issue) => {
        const path = issue.path.length > 0 ? `${issue.path.join(".")}: ` : "";
        return `${path}${issue.message}`;
      })
      .join("; ");
    return {
      ok: false,
      tool: toolName,
      error_code: "validation_error",
      message: `Invalid tool arguments: ${details}`,
      http_status: 400,
      request_id: null,
      retryable: false,
      retry_after_seconds: null,
      guidance: "Fix the invalid input parameters and retry the tool call.",
    };
  }

  const errObj = error as Partial<InboxFoundErrorLike> | null | undefined;
  const status = typeof errObj?.status === "number" ? errObj.status : null;
  const code =
    typeof errObj?.code === "string" && errObj.code.length > 0
      ? errObj.code
      : errObj?.name === "InsufficientBalanceError"
        ? "insufficient_balance"
        : errObj?.name === "AuthenticationError"
          ? "authentication_error"
          : errObj?.name === "RateLimitError"
            ? "rate_limited"
            : errObj?.name === "TimeoutError"
              ? "timeout"
              : errObj?.name === "ValidationError"
                ? "validation_error"
                : "tool_execution_error";
  const requestId =
    typeof errObj?.requestId === "string" ? errObj.requestId : null;
  const retryAfterSeconds =
    typeof errObj?.retryAfterMs === "number"
      ? Number((errObj.retryAfterMs / 1000).toFixed(2))
      : null;
  const rawMessage =
    error instanceof Error
      ? error.message
      : typeof error === "string"
        ? error
        : "Unexpected error while calling InboxFound.";
  const message = redactSecrets(rawMessage);

  if (status === 402 || code === "insufficient_balance") {
    return {
      ok: false,
      tool: toolName,
      error_code: "insufficient_balance",
      message,
      http_status: status ?? 402,
      request_id: requestId,
      retryable: false,
      retry_after_seconds: null,
      guidance:
        "Stop issuing paid lookups and inform the user that the InboxFound prepaid wallet needs top-up. You can call inboxfound_check_balance ($0.00) to inspect remaining funds.",
    };
  }

  if (status === 401 || status === 403 || code === "authentication_error") {
    return {
      ok: false,
      tool: toolName,
      error_code: "authentication_error",
      message,
      http_status: status ?? 401,
      request_id: requestId,
      retryable: false,
      retry_after_seconds: null,
      guidance:
        "API key is missing, invalid, or lacks the required scope ('find' or 'verify'). Ask the user to verify INBOXFOUND_API_KEY.",
    };
  }

  if (status === 429 || code === "rate_limited") {
    return {
      ok: false,
      tool: toolName,
      error_code: "rate_limited",
      message,
      http_status: status ?? 429,
      request_id: requestId,
      retryable: true,
      retry_after_seconds: retryAfterSeconds,
      guidance:
        retryAfterSeconds !== null
          ? `Rate limit hit; wait ${retryAfterSeconds}s before retrying.`
          : "Rate limit hit; pause briefly and retry.",
    };
  }

  if (status === 408 || code === "timeout" || code === "poll_timeout") {
    return {
      ok: false,
      tool: toolName,
      error_code: "timeout",
      message,
      http_status: status ?? 408,
      request_id: requestId,
      retryable: true,
      retry_after_seconds: null,
      guidance:
        "The live mail-server verification timed out. You may safely retry — unresolved jobs are released at $0.00.",
    };
  }

  if (status !== null && status >= 500) {
    return {
      ok: false,
      tool: toolName,
      error_code: code,
      message,
      http_status: status,
      request_id: requestId,
      retryable: true,
      retry_after_seconds: null,
      guidance:
        "Temporary server error at InboxFound. Retry shortly; unresolved requests are not billed.",
    };
  }

  return {
    ok: false,
    tool: toolName,
    error_code: code,
    message,
    http_status: status,
    request_id: requestId,
    retryable: false,
    retry_after_seconds: retryAfterSeconds,
    guidance:
      "Review the error message and input arguments before retrying.",
  };
}

// ---------------------------------------------------------------------------
// Shared Safe Executors
// ---------------------------------------------------------------------------

function buildFindInput(parsed: FindWorkEmailInput): FindInput {
  const hasName = typeof parsed.name === "string" && parsed.name.length > 0;
  const hasFirst =
    typeof parsed.first_name === "string" && parsed.first_name.length > 0;
  const hasLast =
    typeof parsed.last_name === "string" && parsed.last_name.length > 0;

  if (hasName && (hasFirst || hasLast)) {
    throw new z.ZodError([
      {
        code: z.ZodIssueCode.custom,
        path: ["name"],
        message:
          "Provide either 'name' OR both 'first_name' and 'last_name', not both.",
      },
    ]);
  }
  if (hasName) {
    return { name: parsed.name!, domain: parsed.domain };
  }
  if (hasFirst && hasLast) {
    return {
      first_name: parsed.first_name!,
      last_name: parsed.last_name!,
      domain: parsed.domain,
    };
  }
  throw new z.ZodError([
    {
      code: z.ZodIssueCode.custom,
      path: ["name"],
      message: "Provide either 'name' or both 'first_name' and 'last_name'.",
    },
  ]);
}

export async function executeFindWorkEmail(
  client: InboxFoundLike,
  rawInput: unknown,
  options: InboxFoundToolOptions = {},
): Promise<AgentFindOutput | AgentToolErrorPayload> {
  try {
    const parsed = FindWorkEmailInputSchema.parse(rawInput);
    const findInput = buildFindInput(parsed);
    const job = await client.find(findInput);
    return formatFindForAgent(job);
  } catch (error) {
    if (options.throwOnError) {
      throw error;
    }
    return formatErrorForAgent("inboxfound_find_work_email", error);
  }
}

export async function executeVerifyEmail(
  client: InboxFoundLike,
  rawInput: unknown,
  options: InboxFoundToolOptions = {},
): Promise<AgentVerifyOutput | AgentToolErrorPayload> {
  try {
    const parsed = VerifyEmailInputSchema.parse(rawInput);
    const response = await client.verify(parsed.email);
    return formatVerifyForAgent(response, {
      toolName: "inboxfound_verify_email",
    });
  } catch (error) {
    if (options.throwOnError) {
      throw error;
    }
    return formatErrorForAgent("inboxfound_verify_email", error);
  }
}

export async function executeRescueCatchAllEmail(
  client: InboxFoundLike,
  rawInput: unknown,
  options: InboxFoundToolOptions = {},
): Promise<AgentVerifyOutput | AgentToolErrorPayload> {
  try {
    const parsed = RescueCatchAllInputSchema.parse(rawInput);

    // Built-in $0.00 Catch-All Second-Pass local short-circuit:
    // never invokes client.verify for already-decided upstream statuses.
    if (shouldSkipUpstreamStatus(parsed.upstream_status)) {
      return formatVerifyForAgent(
        {
          id: null,
          operation: "verify",
          execution_state: "complete",
          skipped_upstream: true,
          upstream_status: parsed.upstream_status,
          email: parsed.email,
          billing: { status: "skipped_local", charged_micros: 0 },
          charged_micros: 0,
          rate_micros: 0,
          result: null,
        },
        {
          toolName: "inboxfound_rescue_catchall_email",
          upstreamStatus: parsed.upstream_status,
        },
      );
    }

    const response = await client.verify({
      email: parsed.email,
      upstreamStatus: parsed.upstream_status,
      onlyCatchAllOrRisky: true,
    });
    return formatVerifyForAgent(response, {
      toolName: "inboxfound_rescue_catchall_email",
      upstreamStatus: parsed.upstream_status,
    });
  } catch (error) {
    if (options.throwOnError) {
      throw error;
    }
    return formatErrorForAgent("inboxfound_rescue_catchall_email", error);
  }
}

export async function executeCheckBalance(
  client: InboxFoundLike,
  rawInput: unknown = {},
  options: InboxFoundToolOptions = {},
): Promise<AgentAccountOutput | AgentToolErrorPayload> {
  try {
    CheckBalanceInputSchema.parse(rawInput ?? {});
    const account = await client.account();
    return formatAccountForAgent(account, {
      lowBalanceThresholdUsd: options.lowBalanceThresholdUsd,
    });
  } catch (error) {
    if (options.throwOnError) {
      throw error;
    }
    return formatErrorForAgent("inboxfound_check_balance", error);
  }
}

export function parseRawToolArguments(rawArgs: unknown): unknown {
  if (typeof rawArgs === "string") {
    const trimmed = rawArgs.trim();
    if (trimmed.length === 0) {
      return {};
    }
    return JSON.parse(trimmed) as unknown;
  }
  if (rawArgs === null || rawArgs === undefined) {
    return {};
  }
  return rawArgs;
}

export async function executeInboxFoundTool(
  client: InboxFoundLike,
  toolName: string,
  rawArgs: unknown,
  options: InboxFoundToolOptions = {},
): Promise<AgentToolResult> {
  let parsedArgs: unknown;
  try {
    parsedArgs = parseRawToolArguments(rawArgs);
  } catch (error) {
    if (options.throwOnError) {
      throw error;
    }
    return {
      ok: false,
      tool: toolName,
      error_code: "invalid_json_arguments",
      message: `Failed to parse tool arguments as JSON: ${error instanceof Error ? error.message : String(error)}`,
      http_status: 400,
      request_id: null,
      retryable: false,
      retry_after_seconds: null,
      guidance: "Pass a valid JSON object matching the tool parameter schema.",
    };
  }

  switch (toolName) {
    case "inboxfound_find_work_email":
      return executeFindWorkEmail(client, parsedArgs, options);
    case "inboxfound_verify_email":
      return executeVerifyEmail(client, parsedArgs, options);
    case "inboxfound_rescue_catchall_email":
      return executeRescueCatchAllEmail(client, parsedArgs, options);
    case "inboxfound_check_balance":
      return executeCheckBalance(client, parsedArgs, options);
    default: {
      const unknownErr: AgentToolErrorPayload = {
        ok: false,
        tool: toolName,
        error_code: "unknown_tool",
        message: `Unknown InboxFound tool: '${toolName}'.`,
        http_status: 404,
        request_id: null,
        retryable: false,
        retry_after_seconds: null,
        guidance:
          "Use one of: inboxfound_find_work_email, inboxfound_verify_email, inboxfound_rescue_catchall_email, inboxfound_check_balance.",
      };
      if (options.throwOnError) {
        throw new Error(unknownErr.message);
      }
      return unknownErr;
    }
  }
}
