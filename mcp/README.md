# InboxFound Hosted OAuth 2.1 MCP Quick-Connect

InboxFound hosts a stateless Streamable HTTP remote MCP server at:

```text
https://inboxfound.com/api/mcp
```

It implements **Streamable HTTP (`2025-11-25`)** with **OAuth 2.1** (PKCE S256, Dynamic Client Registration, rotating refresh tokens) — no static API keys to paste into desktop or IDE configs.

## Choose Your Client

[Connect to Claude](https://claude.ai/plugins/id/plugin_01HEw5ib4zvTAFjSdHye28Jp) · [Five Claude workflows](https://inboxfound.com/integrations/claude?utm_source=github&utm_medium=referral&utm_campaign=claude#workflows)

| Client | Config / Quickstart | Setup Time |
|---|---|---|
| **Claude Code** | [`claude-code.json`](./claude-code.json) or CLI command below | ~15 seconds |
| **Cursor** | [`cursor.mcp.json`](./cursor.mcp.json) → copy to `.cursor/mcp.json` | ~15 seconds |
| **Codex CLI** | [`codex.toml`](./codex.toml) or CLI command below | ~15 seconds |
| **Claude Desktop / Claude.ai** | [`claude-desktop.md`](./claude-desktop.md) (Connectors UI) | ~20 seconds |
| **ChatGPT (Developer Mode)** | [`chatgpt.md`](./chatgpt.md) (Custom OAuth MCP Connector) | ~30 seconds |

### One-Line CLI Installs

```bash
# Claude Code (then run `/mcp` inside Claude Code to sign in via OAuth)
claude mcp add --transport http inboxfound https://inboxfound.com/api/mcp

# OpenAI Codex CLI
codex mcp add inboxfound --url https://inboxfound.com/api/mcp
codex mcp login inboxfound
```

## Safety Guardrails for Autonomous Agents

- **Hard prepaid spend cap:** Auto top-up is **off by default**, so an autonomous agent can never spend past your prepaid wallet balance.
- **Pay only for definite answers:** `$0.008` per `found` work email, `$0.002` per definite `valid`/`invalid` verification, and `$0.00` for unresolved `catch_all`, `not_found`, `unknown`, or failed lookups.
- **Deterministic same-day deduplication:** If an agent retries the same person/domain or email within the same UTC day without an explicit idempotency key, the cached result replays at `$0.00`.
- **Zero-cost preflight:** Ask your agent to check your InboxFound balance before starting a large batch.

Need help or custom OAuth allowlisting? Contact [jarvis@newbizbot.ai](mailto:jarvis@newbizbot.ai).
