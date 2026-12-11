import type { z } from "zod";
import {
  TOOL_DEFINITIONS,
  executeInboxFoundTool,
} from "./schemas.js";
import type {
  AgentToolResult,
  InboxFoundLike,
  InboxFoundToolName,
  InboxFoundToolOptions,
  JsonSchemaObject,
} from "./types.js";

/** OpenAI Responses API function tool schema. */
export interface OpenAIResponsesFunctionTool {
  type: "function";
  name: InboxFoundToolName;
  description: string;
  parameters: JsonSchemaObject;
  strict: boolean;
}

/** OpenAI Chat Completions API function tool schema. */
export interface OpenAIChatCompletionTool {
  type: "function";
  function: {
    name: InboxFoundToolName;
    description: string;
    parameters: JsonSchemaObject;
    strict: boolean;
  };
}

/**
 * `@openai/agents`-style `tool(...)` descriptor object.
 * Pass each descriptor directly into `tool(descriptor)` from `@openai/agents`.
 */
export interface OpenAIAgentToolDescriptor<
  TSchema extends z.AnyZodObject = z.AnyZodObject,
> {
  name: InboxFoundToolName;
  description: string;
  parameters: TSchema;
  strict: boolean;
  execute: (input: z.infer<TSchema>) => Promise<string>;
}

export interface InboxFoundOpenAIToolBundle {
  /** OpenAI Responses API function tool definitions (`client.responses.create({ tools })`). */
  tools: OpenAIResponsesFunctionTool[];
  /** Explicit alias of `tools` for the OpenAI Responses API. */
  responsesTools: OpenAIResponsesFunctionTool[];
  /** OpenAI Chat Completions API tool definitions (`client.chat.completions.create({ tools })`). */
  chatCompletionTools: OpenAIChatCompletionTool[];
  /** `@openai/agents`-style `tool(...)` descriptor objects with Zod parameters and `execute`. */
  agentTools: OpenAIAgentToolDescriptor[];
  /**
   * Dispatch a tool call by name and JSON string (or object) arguments,
   * returning a JSON string suitable for `function_call_output.output`.
   */
  handleInboxFoundToolCall: (name: string, args: unknown) => Promise<string>;
  /** Same as `handleInboxFoundToolCall`, returning the structured result object. */
  handleToolCallStructured: (
    name: string,
    args: unknown,
  ) => Promise<AgentToolResult>;
}

/**
 * Standalone dispatcher for OpenAI Responses API / Chat Completions tool calls.
 * Always returns a JSON string ready for `function_call_output` or `tool` role messages.
 */
export async function handleInboxFoundToolCall(
  client: InboxFoundLike,
  name: string,
  args: unknown,
  options: InboxFoundToolOptions = {},
): Promise<string> {
  const result = await executeInboxFoundTool(client, name, args, options);
  return JSON.stringify(result);
}

/**
 * Create OpenAI Responses API, Chat Completions API, and `@openai/agents` tool adapters
 * bound to an InboxFound client.
 */
export function createInboxFoundOpenAITools(
  client: InboxFoundLike,
  options: InboxFoundToolOptions = {},
): InboxFoundOpenAIToolBundle {
  const responsesTools: OpenAIResponsesFunctionTool[] = TOOL_DEFINITIONS.map(
    (def) => ({
      type: "function",
      name: def.name,
      description: def.description,
      parameters: def.jsonSchema,
      strict: def.strict,
    }),
  );

  const chatCompletionTools: OpenAIChatCompletionTool[] = TOOL_DEFINITIONS.map(
    (def) => ({
      type: "function",
      function: {
        name: def.name,
        description: def.description,
        parameters: def.jsonSchema,
        strict: def.strict,
      },
    }),
  );

  const agentTools: OpenAIAgentToolDescriptor[] = TOOL_DEFINITIONS.map(
    (def) => ({
      name: def.name,
      description: def.description,
      parameters: def.zodSchema,
      strict: def.strict,
      execute: async (input: unknown) =>
        handleInboxFoundToolCall(client, def.name, input, options),
    }),
  );

  return {
    tools: responsesTools,
    responsesTools,
    chatCompletionTools,
    agentTools,
    handleInboxFoundToolCall: (name: string, args: unknown) =>
      handleInboxFoundToolCall(client, name, args, options),
    handleToolCallStructured: (name: string, args: unknown) =>
      executeInboxFoundTool(client, name, args, options),
  };
}
