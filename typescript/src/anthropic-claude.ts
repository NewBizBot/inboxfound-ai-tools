import { TOOL_DEFINITIONS, executeInboxFoundTool } from "./schemas.js";
import type {
  InboxFoundLike,
  InboxFoundToolName,
  InboxFoundToolOptions,
  JsonSchemaObject,
} from "./types.js";

/** Anthropic Messages API tool definition block. */
export interface AnthropicToolDefinition {
  name: InboxFoundToolName;
  description: string;
  input_schema: JsonSchemaObject;
}

/** Incoming Anthropic `tool_use` content block. */
export interface AnthropicToolUseBlock {
  type?: "tool_use";
  id: string;
  name: string;
  input: unknown;
}

/** Outgoing Anthropic `tool_result` content block. */
export interface AnthropicToolResultBlock {
  type: "tool_result";
  tool_use_id: string;
  content: string;
  is_error: boolean;
}

export interface InboxFoundClaudeToolBundle {
  /** Tool blocks ready for `anthropic.messages.create({ tools })`. */
  tools: AnthropicToolDefinition[];
  /** Execute an Anthropic `tool_use` block and return a ready-to-send `tool_result` block. */
  executeClaudeToolUse: (
    block: AnthropicToolUseBlock,
  ) => Promise<AnthropicToolResultBlock>;
}

/**
 * Execute an Anthropic Messages API `tool_use` block against an InboxFound client
 * and format the response as a `tool_result` content block.
 */
export async function executeClaudeToolUse(
  client: InboxFoundLike,
  block: AnthropicToolUseBlock,
  options: InboxFoundToolOptions = {},
): Promise<AnthropicToolResultBlock> {
  const result = await executeInboxFoundTool(
    client,
    block.name,
    block.input,
    options,
  );
  return {
    type: "tool_result",
    tool_use_id: block.id,
    content: JSON.stringify(result),
    is_error: !result.ok,
  };
}

/**
 * Create Anthropic Messages / Claude Agent SDK tool definitions and a bound executor.
 */
export function createInboxFoundClaudeTools(
  client: InboxFoundLike,
  options: InboxFoundToolOptions = {},
): InboxFoundClaudeToolBundle {
  const tools: AnthropicToolDefinition[] = TOOL_DEFINITIONS.map((def) => ({
    name: def.name,
    description: def.description,
    input_schema: def.jsonSchema,
  }));

  return {
    tools,
    executeClaudeToolUse: (block: AnthropicToolUseBlock) =>
      executeClaudeToolUse(client, block, options),
  };
}
