/**
 * Example: SDR research & Catch-All Second-Pass agent using Vercel AI SDK + InboxFound.
 *
 * Prerequisites:
 *   npm install ai @ai-sdk/openai inboxfound inboxfound-ai-tools
 *   export INBOXFOUND_API_KEY="ak_your_api_key"
 *   export OPENAI_API_KEY="sk-your-openai-key"
 *
 * Run:
 *   npx tsx examples/vercel-ai-sdr.ts
 */

import { generateText, stepCountIs } from "ai";
import { openai } from "@ai-sdk/openai";
import { InboxFound } from "inboxfound";
import { createInboxFoundVercelTools } from "../src/vercel-ai.js";

async function main(): Promise<void> {
  const client = new InboxFound({
    apiKey: process.env.INBOXFOUND_API_KEY,
  });

  const tools = createInboxFoundVercelTools(client, {
    lowBalanceThresholdUsd: 1.0,
  });

  const { text, steps } = await generateText({
    model: openai("gpt-4.1-mini"),
    tools,
    stopWhen: stepCountIs(5),
    system: [
      "You are a B2B sales research assistant.",
      "Always call inboxfound_check_balance ($0.00) before paid lookups.",
      "Use inboxfound_rescue_catchall_email whenever an upstream verifier status is already known so decided valid/invalid leads skip at $0.00.",
    ].join(" "),
    prompt: [
      "1. Check our InboxFound balance first.",
      "2. Find the work email for Rachel Okafor at example.com.",
      "3. Rescue these upstream verifier rows:",
      "   - rachel@example.com (upstream_status: catch_all)",
      "   - alex@example.com (upstream_status: valid)",
      "Summarize which emails are safe to send and total InboxFound spend.",
    ].join("\n"),
  });

  console.log("Steps executed:", steps.length);
  console.log(text);
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
