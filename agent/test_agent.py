"""Live demo conversation with code checks. Run from repo root: python -m agent.test_agent"""

import asyncio
import re
import sys
import time

from dotenv import load_dotenv

load_dotenv("agent/.env")

from google.adk.agents.run_config import RunConfig  # noqa: E402
from google.adk.runners import InMemoryRunner  # noqa: E402
from google.genai import types  # noqa: E402

from .agent import root_agent  # noqa: E402

TURNS = [
    "Tenant on the 1300 block of St Nicholas Avenue. No hot water and the apartment is "
    "freezing. Nonpayment hearing Monday December 14. Household of 3, income $38,000 a "
    "year. Are there open violations that corroborate this?",
    "Why did you leave out other alarming records?",
    "Draft the brief.",
]


async def main() -> int:
    runner = InMemoryRunner(agent=root_agent, app_name="demo")
    session = await runner.session_service.create_session(app_name="demo", user_id="u")
    called, answers = [], []
    for turn in TURNS:
        start, answer = time.perf_counter(), ""
        async for event in runner.run_async(
            user_id="u",
            session_id=session.id,
            new_message=types.Content(role="user", parts=[types.Part(text=turn)]),
            run_config=RunConfig(max_llm_calls=12),
        ):
            called += [c.name for c in event.get_function_calls()]
            for resp in event.get_function_responses():
                if resp.response.get("status") == "error":
                    print("TOOL ERROR", resp.name, resp.response)
            if event.is_final_response() and event.content and event.content.parts:
                answer = "".join(p.text or "" for p in event.content.parts if not p.thought)
        answers.append(answer)
        print(f"\n>>> {turn}\n{answer}\n[{time.perf_counter() - start:.1f}s]")

    brief = answers[-1]
    # A decoy counts as evidence if it is listed before the excluded section or in the memo.
    evidence = re.split(r"excluded records", brief, flags=re.I)[0]
    evidence += brief[brief.rfind("DRAFT"):] if "DRAFT" in brief else ""
    checks = {
        "searched complaints": "search_complaints" in called,
        "looked up statutes": "get_statutes" in called,
        "screened programs": "check_relief_programs" in called,
        "got neighborhood context": "get_neighborhood_context" in called,
        "cites both hot water records": all(
            i in brief for i in ("NYC-19346146", "NYC-19346149")),
        "no decoy listed as evidence": "DECOY" not in evidence,
        "labels filings as modeled": "modeled" in brief.lower(),
        "marks memo as draft": "DRAFT" in brief,
    }
    print(f"\ntools called: {called}")
    for name, passed in checks.items():
        print(f"{'PASS' if passed else 'FAIL'}  {name}")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(asyncio.wait_for(main(), timeout=420)))
