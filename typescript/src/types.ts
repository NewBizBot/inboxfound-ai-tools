/**
 * Structural types matching `inboxfound` (`github:NewBizBot/inboxfound-js`)
 * so any `new InboxFound()` instance or compatible client works with zero friction.
 */

export type ApiKeyScope = "find" | "verify";

export type ExecutionState =
  | "queued"
  | "running"
  | "complete"
  | "incomplete"
  | "review";

export type BillingState = "reserved" | "charged" | "released";

export type VerifyStatus = "valid" | "invalid" | "catch_all" | "unknown";

export type VerifyReason =
  | "recipient_accepted"
  | "profile_linked"
  | "recipient_rejected"
  | "domain_cannot_receive"
  | "catch_all_domain"
  | "policy_block"
  | "temporary_failure"
  | "insufficient_evidence";

export type FindStatus = "found" | "not_found" | "unknown";

export type FindReason =
  | "qualified"
  | "all_rejected"
  | "ambiguous"
  | "unconfirmed"
  | "unavailable";

export type FindConfidence = "high" | "medium" | "low";

export type FindMailbox =
  | "valid"
  | "invalid"
  | "catch_all"
  | "unknown"
  | "unverified";

export interface VerifyResult {
  operation: "verify";
  email: string | null;
  status: VerifyStatus;
  reason: VerifyReason;
  provider: string | null;
  domain: string | null;
  catch_all: boolean | null;
  role: boolean;
  free: boolean;
  disposable: boolean;
  retryable: boolean;
  checked_at: string | null;
}

export interface FindResult {
  operation: "find";
  email: string | null;
  status: FindStatus;
  reason: FindReason;
  confidence: FindConfidence | null;
  mailbox: FindMailbox;
  provider: string | null;
  domain: string | null;
  role: boolean;
  free: boolean;
  disposable: boolean;
}

export interface VerifyJob {
  id: string;
  operation: "verify";
  execution_state: ExecutionState;
  billing: BillingState;
  charged_micros: number;
  rate_micros: number;
  result: VerifyResult | null;
}

export interface FindJob {
  id: string;
  operation: "find";
  execution_state: ExecutionState;
  billing: BillingState;
  charged_micros: number;
  rate_micros: number;
  result: FindResult | null;
}

export interface SkippedVerifyBilling {
  status: "skipped_local";
  charged_micros: 0;
}

export interface SkippedVerifyResponse {
  id: null;
  operation: "verify";
  execution_state: "complete";
  skipped_upstream: true;
  upstream_status: string;
  email: string;
  billing: SkippedVerifyBilling;
  charged_micros: 0;
  rate_micros: 0;
  result: null;
}

export type VerifyResponse = VerifyJob | SkippedVerifyResponse;

export interface AccountEstimates {
  finds: number;
  verifies: number;
}

export interface AccountRates {
  findMicros: number;
  verifyMicros: number;
  findChargingEnabled: boolean;
}

export interface AccountResponse {
  id: string;
  currency: string;
  availableMicros: number;
  purchasedMicros: number;
  reservedMicros: number;
  estimates: AccountEstimates;
  rates: AccountRates;
  scopes: ApiKeyScope[];
  autoTopUpEnabled: boolean;
  checkedAt: string;
}

export type FindInput =
  | {
      name: string;
      domain: string;
    }
  | {
      first_name: string;
      last_name: string;
      domain: string;
    };

export interface SingleJobOptions {
  wait?: boolean | number;
  retryPending?: boolean;
  idempotencyKey?: string;
  poll?: boolean;
  maxPollMs?: number;
  pollIntervalMs?: number;
  signal?: AbortSignal;
}

export type FindOptions = SingleJobOptions;

export type VerifyInput =
  | string
  | {
      email: string;
      upstreamStatus?: string | null;
      onlyCatchAllOrRisky?: boolean;
    };

export interface VerifyOptions extends SingleJobOptions {
  onlyCatchAllOrRisky?: boolean;
  upstreamStatus?: string | null;
}

/**
 * Minimal structural interface satisfied by `InboxFound` from `inboxfound` (`inboxfound-js`)
 * as well as custom wrappers and test doubles.
 */
export interface InboxFoundLike {
  account(options?: { signal?: AbortSignal }): Promise<AccountResponse>;
  find(input: FindInput, options?: FindOptions): Promise<FindJob>;
  verify(input: VerifyInput, options?: VerifyOptions): Promise<VerifyResponse>;
}

export interface InboxFoundErrorLike extends Error {
  status?: number;
  code?: string;
  requestId?: string;
  retryAfterMs?: number;
}

export type InboxFoundToolName =
  | "inboxfound_find_work_email"
  | "inboxfound_verify_email"
  | "inboxfound_rescue_catchall_email"
  | "inboxfound_check_balance";

export interface InboxFoundToolOptions {
  /**
   * Low-balance warning threshold in USD returned by `inboxfound_check_balance`.
   * Defaults to `1.0` ($1.00).
   */
  lowBalanceThresholdUsd?: number;
  /**
   * When `true`, re-throws client/validation errors instead of returning a
   * structured LLM-safe error payload. Defaults to `false`.
   */
  throwOnError?: boolean;
}

export interface AgentFindOutput {
  ok: true;
  tool: "inboxfound_find_work_email";
  job_id: string;
  execution_state: ExecutionState;
  found: boolean;
  email: string | null;
  status: FindStatus;
  reason: FindReason | null;
  confidence: FindConfidence | null;
  mailbox: FindMailbox | null;
  provider: string | null;
  domain: string | null;
  role: boolean;
  free: boolean;
  disposable: boolean;
  safe_to_send: boolean;
  billing: BillingState;
  charged_micros: number;
  charged_usd: number;
  summary: string;
}

export interface AgentVerifyOutput {
  ok: true;
  tool: "inboxfound_verify_email" | "inboxfound_rescue_catchall_email";
  job_id: string | null;
  execution_state: ExecutionState;
  email: string | null;
  status: VerifyStatus | string;
  reason: VerifyReason | "upstream_decided" | null;
  provider: string | null;
  domain: string | null;
  catch_all: boolean | null;
  catch_all_resolved: boolean;
  role: boolean;
  free: boolean;
  disposable: boolean;
  retryable: boolean;
  checked_at: string | null;
  safe_to_send: boolean;
  skipped_upstream: boolean;
  upstream_status: string | null;
  billing: BillingState | "skipped_local";
  charged_micros: number;
  charged_usd: number;
  summary: string;
}

export interface AgentAccountOutput {
  ok: true;
  tool: "inboxfound_check_balance";
  account_id: string;
  currency: string;
  available_usd: number;
  available_micros: number;
  purchased_usd: number;
  reserved_usd: number;
  estimated_finds_remaining: number;
  estimated_verifies_remaining: number;
  rates_usd: {
    find: number;
    verify: number;
    find_charging_enabled: boolean;
  };
  scopes: ApiKeyScope[];
  auto_top_up_enabled: boolean;
  low_balance_warning: boolean;
  can_afford_find: boolean;
  can_afford_verify: boolean;
  checked_at: string;
  summary: string;
}

export interface AgentToolErrorPayload {
  ok: false;
  tool: string;
  error_code: string;
  message: string;
  http_status: number | null;
  request_id: string | null;
  retryable: boolean;
  retry_after_seconds: number | null;
  guidance: string;
}

export type AgentToolResult =
  | AgentFindOutput
  | AgentVerifyOutput
  | AgentAccountOutput
  | AgentToolErrorPayload;

export interface JsonSchemaProperty {
  type: "string" | "boolean" | "number" | "integer" | "object" | "array";
  description: string;
  format?: string;
  minLength?: number;
}

export interface JsonSchemaObject {
  type: "object";
  properties: Record<string, JsonSchemaProperty>;
  required: string[];
  additionalProperties: false;
}

export function isSkippedVerifyResponse(
  response: VerifyResponse,
): response is SkippedVerifyResponse {
  return (
    "skipped_upstream" in response && response.skipped_upstream === true
  );
}
