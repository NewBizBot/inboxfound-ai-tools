"""Example: LangChain Catch-All Second-Pass rescue pipeline with InboxFound.

Prerequisites:
    pip install langchain-core inboxfound
    export INBOXFOUND_API_KEY="ak_your_api_key"

Run:
    PYTHONPATH=python python3 python/examples/langchain_catchall_rescue.py
"""

from __future__ import annotations

from inboxfound import InboxFound

from inboxfound_ai_tools.langchain_tools import get_langchain_tools


def main() -> None:
    with InboxFound() as client:
        tools = {tool.name: tool for tool in get_langchain_tools(client)}

        # 1. Free ($0.00) preflight wallet check
        print("Account preflight:", tools["inboxfound_check_balance"].invoke({}))

        # 2. Upstream 'valid' row short-circuits locally at $0.00 (no HTTP call)
        skipped = tools["inboxfound_rescue_catchall_email"].invoke(
            {"email": "alex@example.com", "upstream_status": "valid"}
        )
        print("Upstream valid (local $0.00 skip):", skipped)

        # 3. Upstream 'catch_all' row resolves via InboxFound live mailbox + profile linkage
        rescued = tools["inboxfound_rescue_catchall_email"].invoke(
            {"email": "rachel@example.com", "upstream_status": "catch_all"}
        )
        print("Upstream catch_all (InboxFound rescue):", rescued)


if __name__ == "__main__":
    main()
