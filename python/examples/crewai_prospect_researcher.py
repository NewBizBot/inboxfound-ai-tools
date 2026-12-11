"""Example: CrewAI prospect researcher with InboxFound tools.

Prerequisites:
    pip install crewai inboxfound
    export INBOXFOUND_API_KEY="ak_your_api_key"
    export OPENAI_API_KEY="sk-your-openai-key"

Run:
    PYTHONPATH=python python3 python/examples/crewai_prospect_researcher.py
"""

from __future__ import annotations

from crewai import Agent, Crew, Task
from inboxfound import InboxFound

from inboxfound_ai_tools.crewai_tools import get_crewai_tools


def main() -> None:
    with InboxFound() as client:
        tools = get_crewai_tools(client)

        researcher = Agent(
            role="B2B Email Verification Specialist",
            goal="Find verified work emails and rescue stuck catch-all leads without wasting credits.",
            backstory=(
                "You check InboxFound wallet balance before starting, skip already-decided "
                "valid/invalid upstream leads at $0.00, and only send verified deliverable emails "
                "to outreach sequences."
            ),
            tools=tools,
            verbose=True,
        )

        task = Task(
            description=(
                "Check the InboxFound balance, find Rachel Okafor at example.com, and run "
                "Catch-All Second-Pass verification on rachel@example.com (upstream: accept_all) "
                "and alex@example.com (upstream: deliverable)."
            ),
            expected_output="A structured deliverability report listing safe_to_send status and USD cost.",
            agent=researcher,
        )

        crew = Crew(agents=[researcher], tasks=[task])
        output = crew.kickoff()
        print(output)


if __name__ == "__main__":
    main()
