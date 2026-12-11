import type { z } from "zod";
import {
  CheckBalanceInputSchema,
  FindWorkEmailInputSchema,
  RescueCatchAllInputSchema,
  TOOL_DESCRIPTIONS,
  VerifyEmailInputSchema,
  executeCheckBalance,
  executeFindWorkEmail,
  executeRescueCatchAllEmail,
  executeVerifyEmail,
  type CheckBalanceInput,
  type FindWorkEmailInput,
  type RescueCatchAllInput,
  type VerifyEmailInput,
} from "./schemas.js";
import type {
  AgentAccountOutput,
  AgentFindOutput,
  AgentToolErrorPayload,
  AgentVerifyOutput,
  InboxFoundLike,
  InboxFoundToolOptions,
} from "./types.js";

/**
 * Vercel AI SDK compatible tool object.
 *
 * Exposes both `inputSchema` (Vercel AI SDK v5/v6) and `parameters`
 * (Vercel AI SDK v4 backwards compatibility) alongside `description` and `execute`.
 */
export interface VercelAIToolDefinition<
  TSchema extends z.ZodTypeAny,
  TResult,
> {
  description: string;
  /** Vercel AI SDK v5+ input schema. */
  inputSchema: TSchema;
  /** Vercel AI SDK v4 compatible alias of `inputSchema`. */
  parameters: TSchema;
  execute: (input: z.infer<TSchema>) => Promise<TResult>;
}

export interface InboxFoundVercelTools {
  inboxfound_find_work_email: VercelAIToolDefinition<
    typeof FindWorkEmailInputSchema,
    AgentFindOutput | AgentToolErrorPayload
  >;
  inboxfound_verify_email: VercelAIToolDefinition<
    typeof VerifyEmailInputSchema,
    AgentVerifyOutput | AgentToolErrorPayload
  >;
  inboxfound_rescue_catchall_email: VercelAIToolDefinition<
    typeof RescueCatchAllInputSchema,
    AgentVerifyOutput | AgentToolErrorPayload
  >;
  inboxfound_check_balance: VercelAIToolDefinition<
    typeof CheckBalanceInputSchema,
    AgentAccountOutput | AgentToolErrorPayload
  >;
}

/**
 * Create drop-in tools for the Vercel AI SDK (`generateText({ tools })` / `streamText({ tools })`).
 *
 * @example
 * ```ts
 * import { generateText } from "ai";
 * import { InboxFound } from "inboxfound";
 * import { createInboxFoundVercelTools } from "inboxfound-ai-tools/vercel-ai";
 *
 * const inboxfound = new InboxFound({ apiKey: process.env.INBOXFOUND_API_KEY });
 * const tools = createInboxFoundVercelTools(inboxfound);
 * ```
 */
export function createInboxFoundVercelTools(
  client: InboxFoundLike,
  options: InboxFoundToolOptions = {},
): InboxFoundVercelTools {
  return {
    inboxfound_find_work_email: {
      description: TOOL_DESCRIPTIONS.inboxfound_find_work_email,
      inputSchema: FindWorkEmailInputSchema,
      parameters: FindWorkEmailInputSchema,
      execute: (input: FindWorkEmailInput) =>
        executeFindWorkEmail(client, input, options),
    },
    inboxfound_verify_email: {
      description: TOOL_DESCRIPTIONS.inboxfound_verify_email,
      inputSchema: VerifyEmailInputSchema,
      parameters: VerifyEmailInputSchema,
      execute: (input: VerifyEmailInput) =>
        executeVerifyEmail(client, input, options),
    },
    inboxfound_rescue_catchall_email: {
      description: TOOL_DESCRIPTIONS.inboxfound_rescue_catchall_email,
      inputSchema: RescueCatchAllInputSchema,
      parameters: RescueCatchAllInputSchema,
      execute: (input: RescueCatchAllInput) =>
        executeRescueCatchAllEmail(client, input, options),
    },
    inboxfound_check_balance: {
      description: TOOL_DESCRIPTIONS.inboxfound_check_balance,
      inputSchema: CheckBalanceInputSchema,
      parameters: CheckBalanceInputSchema,
      execute: (input: CheckBalanceInput) =>
        executeCheckBalance(client, input, options),
    },
  };
}
