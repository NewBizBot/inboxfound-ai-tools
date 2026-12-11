/**
 * Example: OpenAI Responses API & `@openai/agents` integration with InboxFound.
 *
 * Prerequisites:
 *   npm install openai inboxfound inboxfound-ai-tools
 *   # Optional for OpenAI Agents SDK: npm install @openai/agents
 *   export INBOXFOUND_API_KEY="ak_your_api_key"
 *   export OPENAI_API_KEY="sk-your-openai-key"
 *
 * Run:
 *   npx tsx examples/openai-responses-agent.ts
 */

import OpenAI from "openai";
import { InboxFound } from "inboxfound";
import { createInboxFoundOpenAITools } from "../src/openai-agents.js";

async function main(): Promise<void> {
  const openai = new OpenAI();
  const inboxfound = new InboxFound({
    apiKey: process.env.INBOXFOUND_API_KEY,
  });

  const { tools, handleInboxFoundToolCall } =
    createInboxFoundOpenAITools(inboxfound);

  let response = await openai.responses.create({
    model: "gpt-4.1-mini",
    instructions:
      "Check InboxFound balance first, then find Rachel Okafor at example.com and rescue rachel@example.com (upstream_status: catch_all).",
    input:
      "Enrich Rachel Okafor at example.com and confirm whether rachel@example.com is deliverable.",
    tools,
  });

  for (let turn = 0; turn < 5; turn++) {
    const functionCalls = response.output.filter(
      (item): item is OpenAI.Responses.ResponseFunctionToolCall =>
        item.type === "function_call",
    );
    if (functionCalls.length === 0) {
      break;
    }

    const toolOutputs: OpenAI.Responses.ResponseInputItem.FunctionCallOutput[] =
      await Promise.all(
        functionCalls.map(async (call) => ({
          type: "function_call_output",
          call_id: call.call_id,
          output: await handleInboxFoundToolCall(call.name, call.arguments),
        })),
      );

    response = await openai.responses.create({
      model: "gpt-4.1-mini",
      previous_response_id: response.id,
      input: toolOutputs,
      tools,
    });
  }

  console.log(response.output_text);
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
