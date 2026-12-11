import { describe, expect, it, vi } from "vitest";
import {
  JSON_SCHEMAS,
  TOOL_DEFINITIONS,
  createInboxFoundClaudeTools,
  createInboxFoundLangChainTools,
  createInboxFoundOpenAITools,
  createInboxFoundVercelTools,
  executeClaudeToolUse,
  formatAccountForAgent,
  formatFindForAgent,
  formatVerifyForAgent,
  handleInboxFoundToolCall,
  shouldSkipUpstreamStatus,
  type AccountResponse,
  type FindJob,
  type InboxFoundErrorLike,
  type InboxFoundLike,
  type VerifyJob,
} from "../src/index.js";

const TEST_TOKEN = "ak_test_synthetic_token_00000000";

function makeAccount(overrides: Partial<AccountResponse> = {}): AccountResponse {
  return {
    id: "acct_test_001",
    currency: "USD",
    availableMicros: 4_000_000,
    purchasedMicros: 4_000_000,
    reservedMicros: 0,
    estimates: { finds: 500, verifies: 2000 },
    rates: {
      findMicros: 8000,
      verifyMicros: 2000,
      findChargingEnabled: true,
    },
    scopes: ["find", "verify"],
    autoTopUpEnabled: false,
    checkedAt: "2026-12-11T14:00:00.000Z",
    ...overrides,
  };
}

function makeFindJob(overrides: Partial<FindJob> = {}): FindJob {
  return {
    id: "job_find_001",
    operation: "find",
    execution_state: "complete",
    billing: "charged",
    charged_micros: 8000,
    rate_micros: 8000,
    result: {
      operation: "find",
      email: "rachel@example.com",
      status: "found",
      reason: "qualified",
      confidence: "high",
      mailbox: "valid",
      provider: "google_workspace",
      domain: "example.com",
      role: false,
      free: false,
      disposable: false,
    },
    ...overrides,
  };
}

function makeVerifyJob(overrides: Partial<VerifyJob> = {}): VerifyJob {
  return {
    id: "job_verify_001",
    operation: "verify",
    execution_state: "complete",
    billing: "charged",
    charged_micros: 2000,
    rate_micros: 2000,
    result: {
      operation: "verify",
      email: "rachel@example.com",
      status: "valid",
      reason: "profile_linked",
      provider: "google_workspace",
      domain: "example.com",
      catch_all: true,
      role: false,
      free: false,
      disposable: false,
      retryable: false,
      checked_at: "2026-12-11T14:01:00.000Z",
    },
    ...overrides,
  };
}

function createMockClient() {
  const account = vi.fn<InboxFoundLike["account"]>(async () => makeAccount());
  const find = vi.fn<InboxFoundLike["find"]>(async () => makeFindJob());
  const verify = vi.fn<InboxFoundLike["verify"]>(async () => makeVerifyJob());
  const client: InboxFoundLike = { account, find, verify };
  return { client, account, find, verify };
}

function makeApiError(
  name: string,
  message: string,
  extras: Partial<InboxFoundErrorLike>,
): InboxFoundErrorLike {
  const err = new Error(message) as InboxFoundErrorLike;
  err.name = name;
  Object.assign(err, extras);
  return err;
}

describe("JSON Schemas & Formatters", () => {
  it("exposes valid JSON Schema objects for all 4 tools", () => {
    expect(TOOL_DEFINITIONS).toHaveLength(4);
    const names = TOOL_DEFINITIONS.map((d) => d.name);
    expect(names).toEqual([
      "inboxfound_find_work_email",
      "inboxfound_verify_email",
      "inboxfound_rescue_catchall_email",
      "inboxfound_check_balance",
    ]);

    for (const def of TOOL_DEFINITIONS) {
      const schema = JSON_SCHEMAS[def.name];
      expect(schema.type).toBe("object");
      expect(schema.additionalProperties).toBe(false);
      expect(Array.isArray(schema.required)).toBe(true);
      for (const req of schema.required) {
        expect(schema.properties[req]).toBeDefined();
      }
      expect(def.description.length).toBeGreaterThan(25);
      if (def.strict) {
        expect(Object.keys(schema.properties).sort()).toEqual(
          [...schema.required].sort(),
        );
      }
    }
  });

  it("formats find, verify, and account payloads cleanly for LLMs", () => {
    const found = formatFindForAgent(makeFindJob());
    expect(found.ok).toBe(true);
    expect(found.found).toBe(true);
    expect(found.email).toBe("rachel@example.com");
    expect(found.safe_to_send).toBe(true);
    expect(found.charged_usd).toBe(0.008);

    const verified = formatVerifyForAgent(makeVerifyJob());
    expect(verified.ok).toBe(true);
    expect(verified.status).toBe("valid");
    expect(verified.catch_all_resolved).toBe(true);
    expect(verified.safe_to_send).toBe(true);
    expect(verified.charged_usd).toBe(0.002);

    const lowAccount = formatAccountForAgent(
      makeAccount({ availableMicros: 500_000 }),
      { lowBalanceThresholdUsd: 1.0 },
    );
    expect(lowAccount.available_usd).toBe(0.5);
    expect(lowAccount.low_balance_warning).toBe(true);
    expect(lowAccount.auto_top_up_enabled).toBe(false);
    expect(lowAccount.can_afford_find).toBe(true);
    expect(lowAccount.can_afford_verify).toBe(true);
  });

  it("classifies Catch-All Second-Pass upstream statuses accurately", () => {
    expect(shouldSkipUpstreamStatus("valid")).toBe(true);
    expect(shouldSkipUpstreamStatus("Deliverable")).toBe(true);
    expect(shouldSkipUpstreamStatus("invalid")).toBe(true);
    expect(shouldSkipUpstreamStatus("hard-bounce")).toBe(true);
    expect(shouldSkipUpstreamStatus("disposable")).toBe(true);

    expect(shouldSkipUpstreamStatus("catch_all")).toBe(false);
    expect(shouldSkipUpstreamStatus("Accept-All")).toBe(false);
    expect(shouldSkipUpstreamStatus("risky")).toBe(false);
    expect(shouldSkipUpstreamStatus("unknown")).toBe(false);
    expect(shouldSkipUpstreamStatus("tempfail")).toBe(false);
  });
});

describe("Vercel AI SDK adapter", () => {
  it("provides inputSchema + parameters + execute for all 4 tools", async () => {
    const { client, find, verify, account } = createMockClient();
    const tools = createInboxFoundVercelTools(client);

    expect(tools.inboxfound_find_work_email.inputSchema).toBe(
      tools.inboxfound_find_work_email.parameters,
    );

    const bal = await tools.inboxfound_check_balance.execute({});
    expect(account).toHaveBeenCalledTimes(1);
    expect(bal.ok).toBe(true);
    if (bal.ok) {
      expect(bal.available_usd).toBe(4);
      expect(bal.estimated_verifies_remaining).toBe(2000);
    }

    const foundFull = await tools.inboxfound_find_work_email.execute({
      name: "Rachel Okafor",
      domain: "example.com",
    });
    expect(find).toHaveBeenCalledWith({
      name: "Rachel Okafor",
      domain: "example.com",
    });
    expect(foundFull.ok).toBe(true);

    const foundSplit = await tools.inboxfound_find_work_email.execute({
      first_name: "Rachel",
      last_name: "Okafor",
      domain: "example.com",
    });
    expect(find).toHaveBeenCalledWith({
      first_name: "Rachel",
      last_name: "Okafor",
      domain: "example.com",
    });
    expect(foundSplit.ok).toBe(true);

    const verified = await tools.inboxfound_verify_email.execute({
      email: "rachel@example.com",
    });
    expect(verify).toHaveBeenCalledWith("rachel@example.com");
    expect(verified.ok).toBe(true);
  });

  it("short-circuits already-decided upstream rows locally at $0.00", async () => {
    const { client, verify } = createMockClient();
    const tools = createInboxFoundVercelTools(client);

    const skippedValid = await tools.inboxfound_rescue_catchall_email.execute({
      email: "alex@example.com",
      upstream_status: "deliverable",
    });
    expect(verify).not.toHaveBeenCalled();
    expect(skippedValid.ok).toBe(true);
    if (skippedValid.ok) {
      expect(skippedValid.skipped_upstream).toBe(true);
      expect(skippedValid.billing).toBe("skipped_local");
      expect(skippedValid.charged_micros).toBe(0);
      expect(skippedValid.charged_usd).toBe(0);
      expect(skippedValid.status).toBe("valid");
      expect(skippedValid.safe_to_send).toBe(true);
    }

    const skippedInvalid = await tools.inboxfound_rescue_catchall_email.execute({
      email: "bounce@example.com",
      upstream_status: "hard_bounce",
    });
    expect(verify).not.toHaveBeenCalled();
    expect(skippedInvalid.ok).toBe(true);
    if (skippedInvalid.ok) {
      expect(skippedInvalid.skipped_upstream).toBe(true);
      expect(skippedInvalid.status).toBe("invalid");
      expect(skippedInvalid.safe_to_send).toBe(false);
    }

    const rescued = await tools.inboxfound_rescue_catchall_email.execute({
      email: "rachel@example.com",
      upstream_status: "Accept-All",
    });
    expect(verify).toHaveBeenCalledTimes(1);
    expect(verify).toHaveBeenCalledWith({
      email: "rachel@example.com",
      upstreamStatus: "Accept-All",
      onlyCatchAllOrRisky: true,
    });
    expect(rescued.ok).toBe(true);
    if (rescued.ok) {
      expect(rescued.skipped_upstream).toBe(false);
      expect(rescued.catch_all_resolved).toBe(true);
      expect(rescued.charged_usd).toBe(0.002);
    }
  });
});

describe("OpenAI Agents SDK / Responses API adapter", () => {
  it("builds Responses, Chat Completions, and @openai/agents descriptors and dispatches JSON args", async () => {
    const { client, verify } = createMockClient();
    const bundle = createInboxFoundOpenAITools(client);

    expect(bundle.tools).toHaveLength(4);
    expect(bundle.responsesTools).toHaveLength(4);
    expect(bundle.chatCompletionTools).toHaveLength(4);
    expect(bundle.agentTools).toHaveLength(4);
    expect(bundle.responsesTools[1]?.type).toBe("function");
    expect(bundle.chatCompletionTools[1]?.function.name).toBe(
      "inboxfound_verify_email",
    );

    const rawOutput = await bundle.handleInboxFoundToolCall(
      "inboxfound_verify_email",
      JSON.stringify({ email: "rachel@example.com" }),
    );
    const parsed = JSON.parse(rawOutput);
    expect(parsed.ok).toBe(true);
    expect(parsed.status).toBe("valid");
    expect(verify).toHaveBeenCalledTimes(1);

    const rescueAgentTool = bundle.agentTools.find(
      (t) => t.name === "inboxfound_rescue_catchall_email",
    );
    expect(rescueAgentTool).toBeDefined();
    const skippedStr = await rescueAgentTool!.execute({
      email: "alex@example.com",
      upstream_status: "valid",
    });
    expect(JSON.parse(skippedStr).skipped_upstream).toBe(true);
    expect(verify).toHaveBeenCalledTimes(1);

    const standalone = await handleInboxFoundToolCall(
      client,
      "inboxfound_check_balance",
      "{}",
    );
    expect(JSON.parse(standalone).available_usd).toBe(4);
  });
});

describe("LangChain.js adapter", () => {
  it("returns 4 structured tool specs with Zod schemas and func/invoke/call", async () => {
    const { client, find, verify } = createMockClient();
    const tools = createInboxFoundLangChainTools(client);

    expect(tools).toHaveLength(4);
    const findTool = tools.find((t) => t.name === "inboxfound_find_work_email");
    const rescueTool = tools.find(
      (t) => t.name === "inboxfound_rescue_catchall_email",
    );
    expect(findTool?.schema).toBeDefined();

    const findJson = await findTool!.invoke({
      name: "Rachel Okafor",
      domain: "example.com",
    });
    expect(JSON.parse(findJson).email).toBe("rachel@example.com");
    expect(find).toHaveBeenCalledTimes(1);

    const skippedJson = await rescueTool!.func({
      email: "alex@example.com",
      upstream_status: "invalid",
    });
    expect(JSON.parse(skippedJson).skipped_upstream).toBe(true);
    expect(verify).not.toHaveBeenCalled();
  });
});

describe("Anthropic Messages / Claude SDK adapter", () => {
  it("returns input_schema blocks and formats tool_result blocks cleanly", async () => {
    const { client } = createMockClient();
    const { tools, executeClaudeToolUse: runBlock } =
      createInboxFoundClaudeTools(client);

    expect(tools).toHaveLength(4);
    expect(tools[0]?.input_schema.type).toBe("object");
    expect(tools[0]?.input_schema.additionalProperties).toBe(false);

    const resultBlock = await runBlock({
      type: "tool_use",
      id: "toolu_test_001",
      name: "inboxfound_verify_email",
      input: { email: "rachel@example.com" },
    });
    expect(resultBlock.type).toBe("tool_result");
    expect(resultBlock.tool_use_id).toBe("toolu_test_001");
    expect(resultBlock.is_error).toBe(false);
    expect(JSON.parse(resultBlock.content).safe_to_send).toBe(true);

    const unknownBlock = await executeClaudeToolUse(client, {
      id: "toolu_test_002",
      name: "nonexistent_tool",
      input: {},
    });
    expect(unknownBlock.is_error).toBe(true);
    expect(JSON.parse(unknownBlock.content).error_code).toBe("unknown_tool");
  });
});

describe("Error handling & secret redaction", () => {
  it("returns structured LLM-safe errors for 402, 401, 429, validation, and bad JSON", async () => {
    const { client, find, verify } = createMockClient();

    // Missing name / first_name+last_name validation
    const missingName = await createInboxFoundVercelTools(
      client,
    ).inboxfound_find_work_email.execute({
      domain: "example.com",
    });
    expect(missingName.ok).toBe(false);
    if (!missingName.ok) {
      expect(missingName.error_code).toBe("validation_error");
      expect(missingName.retryable).toBe(false);
    }

    // 402 Insufficient balance
    find.mockRejectedValueOnce(
      makeApiError("InsufficientBalanceError", "Insufficient prepaid credit", {
        status: 402,
        code: "insufficient_balance",
        requestId: "req_402",
      }),
    );
    const err402 = JSON.parse(
      await handleInboxFoundToolCall(client, "inboxfound_find_work_email", {
        name: "Rachel Okafor",
        domain: "example.com",
      }),
    );
    expect(err402.ok).toBe(false);
    expect(err402.error_code).toBe("insufficient_balance");
    expect(err402.http_status).toBe(402);
    expect(err402.retryable).toBe(false);

    // 401 with token redaction safety check
    verify.mockRejectedValueOnce(
      makeApiError(
        "AuthenticationError",
        `Unauthorized using Bearer ${TEST_TOKEN}`,
        { status: 401, code: "invalid_api_key" },
      ),
    );
    const claudeErr = await executeClaudeToolUse(client, {
      id: "toolu_auth_err",
      name: "inboxfound_verify_email",
      input: { email: "rachel@example.com" },
    });
    expect(claudeErr.is_error).toBe(true);
    expect(claudeErr.content).not.toContain(TEST_TOKEN);
    expect(JSON.parse(claudeErr.content).error_code).toBe("authentication_error");

    // 429 rate limit with retry_after_seconds
    verify.mockRejectedValueOnce(
      makeApiError("RateLimitError", "Too many requests", {
        status: 429,
        code: "rate_limited",
        retryAfterMs: 3500,
      }),
    );
    const err429 = JSON.parse(
      await handleInboxFoundToolCall(client, "inboxfound_verify_email", {
        email: "rachel@example.com",
      }),
    );
    expect(err429.ok).toBe(false);
    expect(err429.retryable).toBe(true);
    expect(err429.retry_after_seconds).toBe(3.5);

    // Malformed JSON string arguments
    const badJson = JSON.parse(
      await handleInboxFoundToolCall(
        client,
        "inboxfound_verify_email",
        "{not valid json",
      ),
    );
    expect(badJson.ok).toBe(false);
    expect(badJson.error_code).toBe("invalid_json_arguments");

    // Unresolved $0 catch_all and not_found formatting
    const unresolvedVerify = formatVerifyForAgent(
      makeVerifyJob({
        billing: "released",
        charged_micros: 0,
        result: {
          operation: "verify",
          email: "rachel@example.com",
          status: "catch_all",
          reason: "catch_all_domain",
          provider: "self_hosted",
          domain: "example.com",
          catch_all: true,
          role: false,
          free: false,
          disposable: false,
          retryable: false,
          checked_at: "2026-12-11T14:03:00.000Z",
        },
      }),
    );
    expect(unresolvedVerify.ok).toBe(true);
    expect(unresolvedVerify.safe_to_send).toBe(false);
    expect(unresolvedVerify.catch_all_resolved).toBe(false);
    expect(unresolvedVerify.charged_usd).toBe(0);

    const notFound = formatFindForAgent(
      makeFindJob({
        billing: "released",
        charged_micros: 0,
        result: {
          operation: "find",
          email: null,
          status: "not_found",
          reason: "all_rejected",
          confidence: null,
          mailbox: "invalid",
          provider: "google_workspace",
          domain: "example.com",
          role: false,
          free: false,
          disposable: false,
        },
      }),
    );
    expect(notFound.found).toBe(false);
    expect(notFound.safe_to_send).toBe(false);
    expect(notFound.charged_usd).toBe(0);

    // Client-returned SkippedVerifyResponse formatted cleanly
    const sdkSkipped = formatVerifyForAgent({
      id: null,
      operation: "verify",
      execution_state: "complete",
      skipped_upstream: true,
      upstream_status: "disposable",
      email: "temp@example.com",
      billing: { status: "skipped_local", charged_micros: 0 },
      charged_micros: 0,
      rate_micros: 0,
      result: null,
    });
    expect(sdkSkipped.skipped_upstream).toBe(true);
    expect(sdkSkipped.disposable).toBe(true);
    expect(sdkSkipped.safe_to_send).toBe(false);
    expect(sdkSkipped.charged_micros).toBe(0);

    // Opt-in throwOnError rethrows instead of returning structured payload
    await expect(
      handleInboxFoundToolCall(
        client,
        "inboxfound_verify_email",
        { email: "not-an-email" },
        { throwOnError: true },
      ),
    ).rejects.toThrow();
  });
});
