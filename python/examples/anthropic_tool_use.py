"""Example: Anthropic Python SDK Messages API tool-use loop with InboxFound.

Prerequisites:
    pip install anthropic inboxfound
    export INBOXFOUND_API_KEY="ak_your_api_key"
    export ANTHROPIC_API_KEY="sk-ant-your-key"

Run:
    PYTHONPATH=python python3 python/examples/anthropic_tool_use.py
"""

from __future__ import annotations

import anthropic
from inboxfound import InboxFound

from inboxfound_ai_tools.anthropic_tools import execute_tool_use_block, get_anthropic_tools


def main() -> None:
    claude = anthropic.Anthropic()
    tools = get_anthropic_tools()

    messages: list[dict[str, object]] = [
        {
            "role": "user",
            "content": (
                "Check my InboxFound balance first, then find Rachel Okafor at example.com "
                "and rescue rachel@example.com (upstream status: catch_all)."
            ),
        }
    ]

    with InboxFound() as client:
        for _ in range(5):
            response = claude.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=1024,
                tools=tools,  # type: ignore[arg-type]
                messages=messages,  # type: ignore[arg-type]
            )

            tool_uses = [block for block in response.content if block.type == "tool_use"]
            if not tool_uses:
                text = "\n".join(
                    block.text for block in response.content if getattr(block, "type", "") == "text"
                )
                print(text)
                return

            messages.append({"role": "assistant", "content": response.content})
            tool_results = [execute_tool_use_block(client, block) for block in tool_uses]
            messages.append({"role": "user", "content": tool_results})


if __name__ == "__main__":
    main()
