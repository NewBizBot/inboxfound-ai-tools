/**
 * Example: LangChain.js Catch-All Second-Pass tools with InboxFound.
 *
 * Prerequisites:
 *   npm install @langchain/core inboxfound inboxfound-ai-tools
 *   export INBOXFOUND_API_KEY="ak_your_api_key"
 *
 * Run:
 *   npx tsx examples/langchain-catchall-agent.ts
 */

import { DynamicStructuredTool } from "@langchain/core/tools";
import { InboxFound } from "inboxfound";
import { createInboxFoundLangChainTools } from "../src/langchain.js";

async function main(): Promise<void> {
  const client = new InboxFound({
    apiKey: process.env.INBOXFOUND_API_KEY,
  });

  const lcTools = createInboxFoundLangChainTools(client).map(
    (spec) => new DynamicStructuredTool(spec),
  );

  const rescueTool = lcTools.find(
    (t) => t.name === "inboxfound_rescue_catchall_email",
  );
  if (!rescueTool) {
    throw new Error("Missing rescue tool");
  }

  // Already-decided upstream row short-circuits locally at $0.00 (zero HTTP calls)
  const skipped = await rescueTool.invoke({
    email: "alex@example.com",
    upstream_status: "valid",
  });
  console.log("Skipped row ($0.00):", skipped);

  // Catch-all row resolves via InboxFound live mailbox + profile linkage
  const rescued = await rescueTool.invoke({
    email: "rachel@example.com",
    upstream_status: "catch_all",
  });
  console.log("Rescued row:", rescued);
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
