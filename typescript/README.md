# InboxFound AI tools for TypeScript

Give your agent four tools to find work emails, verify mailboxes, recheck catch-all results and inspect the available balance. Use them with the OpenAI Responses API, OpenAI Agents SDK, Vercel AI SDK, LangChain or Claude.

```sh
npm install --allow-remote=root --ignore-scripts https://github.com/NewBizBot/inboxfound-js/releases/download/v1.0.0/inboxfound-1.0.0.tgz \
  https://github.com/NewBizBot/inboxfound-ai-tools/releases/download/v1.0.0/inboxfound-ai-tools-1.0.0.tgz
```

## Try a local decision

Save this example in an `.mjs` file and run it with Node.js 18 or newer. The upstream verifier has already marked the address valid, so this example needs no key, calls no API and spends no credit.

```js
import { InboxFound } from "inboxfound";
import { createInboxFoundOpenAITools } from "inboxfound-ai-tools/openai-agents";

const tools = createInboxFoundOpenAITools(new InboxFound());
const result = await tools.handleToolCallStructured(
  "inboxfound_rescue_catchall_email",
  { email: "sample@example.invalid", upstream_status: "valid" },
);
console.log(result);
```

For live checks, [create a scoped API key](https://inboxfound.com/app/keys) and set `INBOXFOUND_API_KEY` on your server. Call `inboxfound_check_balance` before processing a list. A qualified find costs $0.008 and a valid or invalid verification costs $0.002. Unresolved catch-alls cost $0.

[Framework examples](https://github.com/NewBizBot/inboxfound-ai-tools/tree/main/typescript/examples) · [Agent guide](https://inboxfound.com/guides/ai-agent-email-enrichment?utm_source=github&utm_medium=package&utm_campaign=ai_tools) · [Get started](https://inboxfound.com/sign-up?utm_source=github&utm_medium=package&utm_campaign=ai_tools)

## Local development with Bun 1.5

Use `bun install --frozen-lockfile --linker hoisted --ignore-scripts` for development. Keep the npm lockfile for Node workflows. After changing dependencies with npm, regenerate `bun.lock` with `bun pm migrate --force` and commit both lockfiles.

Run `npm test` for isolated Bun tests or `npm run test:vitest` for Node compatibility. Use `bun run format` to format source files.
