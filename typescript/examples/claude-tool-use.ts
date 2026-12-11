/**
 * Example: Anthropic Messages API tool-use loop with InboxFound.
 *
 * Prerequisites:
 *   npm install @anthropic-ai/sdk inboxfound inboxfound-ai-tools
 *   export INBOXFOUND_API_KEY="ak_your_api_key"
 *   export ANTHROPIC_API_KEY="sk-ant-your-key"
 *
 * Run:
 *   npx tsx examples/claude-tool-use.ts
 */

import Anthropic from "@anthropic-ai/sdk";
import { InboxFound } from "inboxfound";
import { createInboxFoundClaudeTools } from "../src/anthropic-claude.js";

async function main(): Promise<void> {
  const anthropic = new Anthropic();
  const inboxfound = new InboxFound({
    apiKey: process.env.INBOXFOUND_API_KEY,
  });

  const { tools, executeClaudeToolUse } =
    createInboxFoundClaudeTools(inboxfound);

  const messages: Anthropic.MessageParam[] = [
    {
      role: "user",
      content:
        "Check my InboxFound balance first. Then find Rachel Okafor's work email at example.com and rescue rachel@example.com (upstream status: accept_all).",
    },
  ];

  for (let turn = 0; turn < 5; turn++) {
    const response = await anthropic.messages.create({
      model: "claude-sonnet-4-20250514",
      max_tokens: 1024,
      tools,
      messages,
    });

    const toolUses = response.content.filter(
      (block): block is Anthropic.ToolUseBlock => block.type === "tool_use",
    );

    if (toolUses.length === 0) {
      const text = response.content
        .filter((block): block is Anthropic.TextBlock => block.type === "text")
        .map((block) => block.text)
        .join("\n");
      console.log(text);
      return;
    }

    messages.push({ role: "assistant", content: response.content });

    const toolResults = await Promise.all(
      toolUses.map((block) => executeClaudeToolUse(block)),
    );

    messages.push({
      role: "user",
      content: toolResults,
    });
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
