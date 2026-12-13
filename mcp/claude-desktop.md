# Connect InboxFound to Claude Desktop & Claude.ai

InboxFound is available via OAuth 2.1 Remote MCP (no local Node/Python bridge or static API key required).

## Connect through the Claude directory

1. [Open InboxFound in Claude](https://claude.ai/plugins/id/plugin_01HEw5ib4zvTAFjSdHye28Jp) and choose **Connect**.
2. Sign in to InboxFound and review the requested permissions.
3. Return to Claude and run this free connection check.

> Use only InboxFound get_account. Show my balance and current rates. Do not submit lookups or spend credits.

[Five Claude workflows](https://inboxfound.com/integrations/claude?utm_source=github&utm_medium=referral&utm_campaign=claude#workflows)

Review the rows and maximum cost before approving a live lookup. Only attach files you have permission to share. The CSV audit prompt estimates costs without sending rows to InboxFound.

## Manual setup

If your workspace permits custom connectors, use `https://inboxfound.com/api/mcp` with OAuth. You can revoke access from [InboxFound API keys](https://inboxfound.com/app/keys).
