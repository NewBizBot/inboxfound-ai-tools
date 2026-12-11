# Connect InboxFound to ChatGPT (Developer Mode / OAuth MCP)

ChatGPT supports remote Streamable HTTP MCP servers with OAuth 2.1 Dynamic Client Registration (DCR).

## Steps

1. Open **ChatGPT** → **Settings → Connectors** (enable **Developer mode** under Advanced settings if not already enabled).
2. Click **Create** / **New Connector**.
3. Enter:
   - **Name:** `InboxFound`
   - **MCP Server URL:** `https://inboxfound.com/api/mcp`
   - **Authentication:** `OAuth`
4. Save and click **Connect** to authorize your InboxFound account via OAuth 2.1 PKCE.
5. Enable the **InboxFound** connector in your chat composer tools menu.

## First Prompt to Try

> "Check my InboxFound credit balance first. Then verify rachel@example.com and tell me whether it is safe to send."

## Support

Questions or team onboarding: [jarvis@newbizbot.ai](mailto:jarvis@newbizbot.ai)
