# InboxFound AI Agent Tool Pack

Official, framework-native **AI agent tools** and **MCP quick-connect configs** for [InboxFound](https://inboxfound.com) — live B2B work email finding, mailbox verification, and **Catch-All Second-Pass** identity resolution.

Drop typed, LLM-friendly tools directly into **Vercel AI SDK**, **OpenAI Agents SDK / Responses API**, **LangChain (JS & Python)**, **CrewAI**, and **Anthropic Claude SDK** — or connect any MCP client via one-click **OAuth 2.1 Remote MCP** (`https://inboxfound.com/api/mcp`).

Documentation: [docs.inboxfound.com](https://docs.inboxfound.com) · SDK Portal: [inboxfound.com/integrations/sdk](https://inboxfound.com/integrations/sdk) · Support: [jarvis@newbizbot.ai](mailto:jarvis@newbizbot.ai)

---

[Connect to Claude](https://claude.ai/plugins/id/plugin_01HEw5ib4zvTAFjSdHye28Jp) · [Five Claude workflows](https://inboxfound.com/integrations/claude?utm_source=github&utm_medium=referral&utm_campaign=claude#workflows)

## Try the CSV audit

[Open in Google Colab](https://colab.research.google.com/github/NewBizBot/inboxfound-ai-tools/blob/main/notebooks/InboxFound_CSV_Audit.ipynb) or [inspect the notebook](notebooks/InboxFound_CSV_Audit.ipynb). Run all cells with synthetic data first. The notebook estimates costs and filters Apollo, ZeroBounce, MillionVerifier and generic CSV exports without an API key. Colab uploads go to a Google-hosted runtime. Use the local skill below to keep data on your machine.

## Install the InboxFound skill

Use [the InboxFound skill](skills/inboxfound/SKILL.md) in Claude Code, Codex or another compatible agent.

```sh
npx skills add NewBizBot/inboxfound-ai-tools --skill inboxfound
```

Try asking “Audit my Apollo CSV locally and show how many catch-all addresses are worth rechecking. Keep the file on my machine.” The Python 3.10+ preview also reads ZeroBounce and MillionVerifier exports. It requires no API key.

For live checks, connect [InboxFound MCP](mcp/README.md) and confirm the spend. You can also [create an aggregate report in the browser](https://inboxfound.com/tools/catch-all-email-recovery?utm_source=github&utm_medium=skill).

## Hosted OAuth 2.1 MCP vs. Direct SDK Tool Pack

| Use Case | Recommended Path | Why |
|---|---|---|
| **Claude Code, Cursor, Codex CLI, Claude Desktop, ChatGPT** | **Hosted OAuth 2.1 MCP** (`https://inboxfound.com/api/mcp`) — see [`mcp/`](./mcp/README.md) | Zero code, zero static API keys in config files (OAuth 2.1 PKCE + DCR + rotating refresh tokens), hard prepaid cap. |
| **Custom AI Apps & Autonomous Agents** (Vercel AI SDK, OpenAI Agents, LangChain, CrewAI, Claude SDK) | **Direct SDK Tool Pack** (`typescript/` + `python/`) backed by [`inboxfound-js`](https://github.com/NewBizBot/inboxfound-js) or [`inboxfound-python`](https://github.com/NewBizBot/inboxfound-python) | In-process execution, strict Zod / JSON Schema validation, built-in `$0.00` Catch-All Second-Pass local skip, structured non-throwing LLM error payloads, and server-side API key control. |

---

## Included Tools (All 5 Agent Ecosystems)

Every TypeScript and Python adapter exposes the same 4 canonical, LLM-ergonomic tools:

| Tool Name | Purpose | Pricing |
|---|---|---|
| `inboxfound_find_work_email` | Find & live-verify a B2B work email from `{ name, domain }` or `{ first_name, last_name, domain }` (inline catch-all profile linkage included) | **`$0.008`** only on `status="found"` (`$0.00` on `not_found`/`unknown`/failed) |
| `inboxfound_verify_email` | Live-verify an email address, resolving catch-all domains on Google Workspace, Microsoft 365, and enterprise gateways | **`$0.002`** only on definite `valid`/`invalid` (`$0.00` on unresolved `catch_all`/`unknown`/failed) |
| `inboxfound_rescue_catchall_email` | **Catch-All Second-Pass**: skips already-decided upstream `valid`/`invalid` leads locally at **`$0.00`** with zero API calls; verifies only `catch_all`/`accept_all`/`risky`/`unknown` leads via InboxFound | **`$0.00`** local skip for decided rows · **`$0.002`** on definite resolution |
| `inboxfound_check_balance` | Preflight wallet balance, remaining find/verify estimates, rates, scopes, and Auto top-up status | **`$0.00`** (always free) |

---

## Framework Quickstart Table

| Ecosystem | Language | Adapter Module | Entry Point | Example |
|---|---|---|---|---|
| **Vercel AI SDK** (`generateText` / `streamText`) | TypeScript | [`typescript/src/vercel-ai.ts`](./typescript/src/vercel-ai.ts) | `createInboxFoundVercelTools(client)` | [`vercel-ai-sdr.ts`](./typescript/examples/vercel-ai-sdr.ts) |
| **OpenAI Agents SDK / Responses API** | TypeScript | [`typescript/src/openai-agents.ts`](./typescript/src/openai-agents.ts) | `createInboxFoundOpenAITools(client)` | [`openai-responses-agent.ts`](./typescript/examples/openai-responses-agent.ts) |
| **OpenAI Agents SDK / Responses API** | Python | [`python/inboxfound_ai_tools/openai_agents.py`](./python/inboxfound_ai_tools/openai_agents.py) | `as_function_tools(client)` / `dispatch_tool_call(...)` | [`openai_agents_sdr.py`](./python/examples/openai_agents_sdr.py) |
| **LangChain.js** (`DynamicStructuredTool` / `tool`) | TypeScript | [`typescript/src/langchain.ts`](./typescript/src/langchain.ts) | `createInboxFoundLangChainTools(client)` | [`langchain-catchall-agent.ts`](./typescript/examples/langchain-catchall-agent.ts) |
| **LangChain Python** (`StructuredTool`) | Python | [`python/inboxfound_ai_tools/langchain_tools.py`](./python/inboxfound_ai_tools/langchain_tools.py) | `get_langchain_tools(client)` | [`langchain_catchall_rescue.py`](./python/examples/langchain_catchall_rescue.py) |
| **CrewAI** (`BaseTool`) | Python | [`python/inboxfound_ai_tools/crewai_tools.py`](./python/inboxfound_ai_tools/crewai_tools.py) | `get_crewai_tools(client)` | [`crewai_prospect_researcher.py`](./python/examples/crewai_prospect_researcher.py) |
| **Anthropic Claude SDK** (Messages API) | TypeScript | [`typescript/src/anthropic-claude.ts`](./typescript/src/anthropic-claude.ts) | `createInboxFoundClaudeTools(client)` | [`claude-tool-use.ts`](./typescript/examples/claude-tool-use.ts) |
| **Anthropic Claude SDK** (Messages API) | Python | [`python/inboxfound_ai_tools/anthropic_tools.py`](./python/inboxfound_ai_tools/anthropic_tools.py) | `get_anthropic_tools()` + `handle_tool_use(...)` | [`anthropic_tool_use.py`](./python/examples/anthropic_tool_use.py) |
| **Hosted Remote MCP** (Claude Code, Cursor, Codex, ChatGPT, Claude Desktop) | JSON / TOML | [`mcp/`](./mcp/README.md) | `https://inboxfound.com/api/mcp` | [`mcp/README.md`](./mcp/README.md) |

---

## Installation

Install both the SDK and the matching adapters in your project. These versioned packages include the compiled code and type information.

```sh
# Node.js 18+
npm install --allow-remote=root --ignore-scripts https://github.com/NewBizBot/inboxfound-js/releases/download/v1.0.0/inboxfound-1.0.0.tgz \
  https://github.com/NewBizBot/inboxfound-ai-tools/releases/download/v1.0.0/inboxfound-ai-tools-1.0.0.tgz

# Python 3.10+
python -m pip install https://github.com/NewBizBot/inboxfound-python/releases/download/v1.0.0/inboxfound-1.0.0-py3-none-any.whl \
  https://github.com/NewBizBot/inboxfound-ai-tools/releases/download/v1.0.0/inboxfound_ai_tools-1.0.0-py3-none-any.whl
```

Try the [TypeScript example](./typescript/README.md) or [Python example](./python/README.md) offline. For live checks, [create a scoped API key](https://inboxfound.com/app/keys) and set `INBOXFOUND_API_KEY` in your server environment.

## Quick Copy-Paste Snippets

### TypeScript — Vercel AI SDK

```ts
import { generateText, stepCountIs } from "ai";
import { openai } from "@ai-sdk/openai";
import { InboxFound } from "inboxfound";
import { createInboxFoundVercelTools } from "inboxfound-ai-tools/vercel-ai";

const client = new InboxFound({ apiKey: process.env.INBOXFOUND_API_KEY });
const tools = createInboxFoundVercelTools(client);

const { text } = await generateText({
  model: openai("gpt-4.1-mini"),
  tools,
  stopWhen: stepCountIs(5),
  prompt:
    "Check my InboxFound balance, find Rachel Okafor at example.com, and rescue rachel@example.com (upstream status: catch_all).",
});
```

### TypeScript — OpenAI Responses API & `@openai/agents`

```ts
import { InboxFound } from "inboxfound";
import { createInboxFoundOpenAITools } from "inboxfound-ai-tools/openai-agents";

const client = new InboxFound({ apiKey: process.env.INBOXFOUND_API_KEY });
const { tools, agentTools, handleInboxFoundToolCall } =
  createInboxFoundOpenAITools(client);

// Responses API: pass `tools` to `openai.responses.create({ tools })`, then dispatch calls:
const outputJson = await handleInboxFoundToolCall(
  "inboxfound_rescue_catchall_email",
  JSON.stringify({ email: "rachel@example.com", upstream_status: "catch_all" }),
);

// Or `@openai/agents`: wrap each descriptor with `tool(descriptor)` from "@openai/agents".
```

### TypeScript — Anthropic Claude Messages API

```ts
import { InboxFound } from "inboxfound";
import { createInboxFoundClaudeTools } from "inboxfound-ai-tools/anthropic-claude";

const client = new InboxFound({ apiKey: process.env.INBOXFOUND_API_KEY });
const { tools, executeClaudeToolUse } = createInboxFoundClaudeTools(client);

// Pass `tools` to `anthropic.messages.create({ tools })`, then execute each `tool_use` block:
// const toolResult = await executeClaudeToolUse(toolUseBlock);
```

### Python — OpenAI Agents SDK, LangChain, CrewAI & Anthropic

```python
from inboxfound import InboxFound
from inboxfound_ai_tools.openai_agents import as_function_tools, dispatch_tool_call
from inboxfound_ai_tools.langchain_tools import get_langchain_tools
from inboxfound_ai_tools.crewai_tools import get_crewai_tools
from inboxfound_ai_tools.anthropic_tools import get_anthropic_tools, handle_tool_use

with InboxFound() as client:  # reads INBOXFOUND_API_KEY
    openai_tools = as_function_tools(client)   # native agents.FunctionTool if openai-agents installed
    lc_tools = get_langchain_tools(client)     # native StructuredTool if langchain_core installed
    crew_tools = get_crewai_tools(client)      # native BaseTool subclasses if crewai installed
    claude_tools = get_anthropic_tools()       # Anthropic Messages API input_schema blocks

    # Catch-All Second-Pass $0.00 local skip for already-decided upstream leads:
    skipped = handle_tool_use(
        client,
        "inboxfound_rescue_catchall_email",
        {"email": "alex@example.com", "upstream_status": "valid"},
    )
    assert skipped["skipped_upstream"] is True and skipped["charged_usd"] == 0.0
```

### One-Line Hosted MCP Connect (Claude Code & Codex CLI)

```bash
# Claude Code (then run /mcp to complete OAuth 2.1 login)
claude mcp add --transport http inboxfound https://inboxfound.com/api/mcp

# OpenAI Codex CLI
codex mcp add inboxfound --url https://inboxfound.com/api/mcp && codex mcp login inboxfound
```

See [`mcp/`](./mcp/README.md) for Cursor (`.cursor/mcp.json`), Claude Desktop, and ChatGPT Developer Mode configs.

---

### Transparent Pay-for-Answers Pricing

| Operation | Billed Outcome | Price | Unresolved / Failed |
|---|---|---:|---:|
| **Email Find** (`inboxfound_find_work_email`) | `status: "found"` (single qualified email) | **$0.008** (`8,000` micros) | **$0.00** |
| **Email Verify** (`inboxfound_verify_email`) | Definite `valid` (incl. catch-all `profile_linked`) or `invalid` | **$0.002** (`2,000` micros) | **$0.00** |
| **Catch-All Second-Pass Local Skip** (`inboxfound_rescue_catchall_email`) | Upstream already `valid` / `invalid` | **$0.00** | Zero API calls |
| **Balance Preflight** (`inboxfound_check_balance`) | Wallet balance, estimates & scopes | **$0.00** | Always free |

---

## Agent Safety Guardrails

1. **Hard prepaid spend cap (Auto top-up off by default):** Autonomous agents can never run up an unbounded bill — lookups stop cleanly with HTTP `402` (`error_code: "insufficient_balance"`) if prepaid balance runs out.
2. **Deterministic same-day deduplication:** Omitted idempotency keys auto-deduplicate per UTC day on InboxFound, so LLM tool retries replay cached results at **`$0.00`**.
3. **Built-in `$0.00` Catch-All Second-Pass local short-circuit:** `inboxfound_rescue_catchall_email` evaluates `upstream_status` locally before calling `client.verify()`, guaranteeing zero HTTP calls and `$0.00` spend on already-decided `valid`/`deliverable`/`invalid`/`bounce`/`disposable` leads.
4. **Free preflight balance checks:** `inboxfound_check_balance` exposes `available_usd`, `estimated_finds_remaining`, `estimated_verifies_remaining`, `can_afford_find`, `can_afford_verify`, and `low_balance_warning` at `$0.00`.
5. **Non-throwing, secret-redacted LLM errors:** All adapters catch validation, auth (`401`/`403`), insufficient-balance (`402`), rate-limit (`429`), timeout (`408`), and malformed-JSON errors, scrub any accidental Bearer / `ak_` strings, and return structured `{ ok: false, error_code, retryable, guidance }` payloads so agent loops recover gracefully.

---

## Local Development & Running Tests

### TypeScript

```bash
cd typescript
npm install
npm run typecheck
npm run build
npm test
```

### Python

```bash
PYTHONPATH=python pytest -v
```

---

## Support & License

- Questions, enterprise volume, or custom agent integrations: [jarvis@newbizbot.ai](mailto:jarvis@newbizbot.ai)
- License: [MIT](./LICENSE) — Copyright (c) 2026 NewBizBot, Inc.
