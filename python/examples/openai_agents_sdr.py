"""Example: SDR research & catch-all rescue agent with OpenAI Agents SDK + InboxFound.

Prerequisites:
    pip install openai-agents inboxfound
    export INBOXFOUND_API_KEY="ak_your_api_key"
    export OPENAI_API_KEY="sk-your-openai-key"

Run:
    PYTHONPATH=python python3 python/examples/openai_agents_sdr.py
"""

from __future__ import annotations

import asyncio

from agents import Agent, Runner
from inboxfound import InboxFound

from inboxfound_ai_tools.openai_agents import as_function_tools


async def main() -> None:
    with InboxFound() as client:
        sdr_agent = Agent(
            name="B2B Prospect Researcher",
            model="gpt-4.1-mini",
            instructions=(
                "Always call inboxfound_check_balance ($0.00) before running paid lookups. "
                "When an upstream verifier status is available, use inboxfound_rescue_catchall_email "
                "so already-decided valid/invalid leads skip locally at $0.00."
            ),
            tools=as_function_tools(client, low_balance_threshold_usd=1.0),
        )

        result = await Runner.run(
            sdr_agent,
            (
                "1. Check our InboxFound balance first.\n"
                "2. Find the work email for Rachel Okafor at example.com.\n"
                "3. Rescue these leads from our upstream verifier:\n"
                "   - rachel@example.com (status: catch_all)\n"
                "   - alex@example.com (status: valid)\n"
                "Report which addresses are safe to send and total InboxFound spend."
            ),
        )
        print(result.final_output)


if __name__ == "__main__":
    asyncio.run(main())
