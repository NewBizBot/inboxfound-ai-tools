# InboxFound AI tools for Python

Give an OpenAI, Claude, LangChain or CrewAI agent four tools to find work emails, verify mailboxes, recheck catch-all results and inspect the available balance.

```sh
python -m pip install https://github.com/NewBizBot/inboxfound-python/releases/download/v1.0.0/inboxfound-1.0.0-py3-none-any.whl \
  https://github.com/NewBizBot/inboxfound-ai-tools/releases/download/v1.0.0/inboxfound_ai_tools-1.0.0-py3-none-any.whl
```

## Inspect the tools offline

Python 3.10 or newer is required. This example needs no key, calls no API and spends no credit.

```python
from inboxfound_ai_tools import get_responses_tools

print([tool["name"] for tool in get_responses_tools()])
```

For live checks, [create a scoped API key](https://inboxfound.com/app/keys) and set `INBOXFOUND_API_KEY` on your server. Call `inboxfound_check_balance` before processing a list. A qualified find costs $0.008 and a valid or invalid verification costs $0.002. Unresolved catch-alls cost $0.

[Framework examples](https://github.com/NewBizBot/inboxfound-ai-tools/tree/main/python/examples) · [Agent guide](https://inboxfound.com/guides/ai-agent-email-enrichment?utm_source=github&utm_medium=package&utm_campaign=ai_tools) · [Get started](https://inboxfound.com/sign-up?utm_source=github&utm_medium=package&utm_campaign=ai_tools)
