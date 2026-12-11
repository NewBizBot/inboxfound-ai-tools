import type { z } from "zod";
import { TOOL_DEFINITIONS, executeInboxFoundTool } from "./schemas.js";
import type {
  InboxFoundLike,
  InboxFoundToolName,
  InboxFoundToolOptions,
} from "./types.js";

/**
 * LangChain.js structured tool specification ready to wrap with
 * `new DynamicStructuredTool(spec)` or `tool(spec.func, spec)` from `@langchain/core/tools`,
 * or invoke directly via `spec.invoke(input)`.
 */
export interface InboxFoundLangChainToolSpec<
  TSchema extends z.AnyZodObject = z.AnyZodObject,
> {
  name: InboxFoundToolName;
  description: string;
  schema: TSchema;
  func: (input: z.infer<TSchema>) => Promise<string>;
  invoke: (input: z.infer<TSchema>) => Promise<string>;
  call: (input: z.infer<TSchema>) => Promise<string>;
}

/**
 * Create 4 LangChain.js structured tool specifications bound to an InboxFound client.
 *
 * @example
 * ```ts
 * import { DynamicStructuredTool } from "@langchain/core/tools";
 * import { InboxFound } from "inboxfound";
 * import { createInboxFoundLangChainTools } from "inboxfound-ai-tools/langchain";
 *
 * const client = new InboxFound({ apiKey: process.env.INBOXFOUND_API_KEY });
 * const tools = createInboxFoundLangChainTools(client).map(
 *   (spec) => new DynamicStructuredTool(spec),
 * );
 * ```
 */
export function createInboxFoundLangChainTools(
  client: InboxFoundLike,
  options: InboxFoundToolOptions = {},
): InboxFoundLangChainToolSpec[] {
  return TOOL_DEFINITIONS.map((def) => {
    const run = async (input: Record<string, unknown>): Promise<string> => {
      const result = await executeInboxFoundTool(
        client,
        def.name,
        input,
        options,
      );
      return JSON.stringify(result);
    };

    return {
      name: def.name,
      description: def.description,
      schema: def.zodSchema,
      func: run,
      invoke: run,
      call: run,
    };
  });
}
