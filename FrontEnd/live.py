"""Bridge between the console and the real agent.

Panels are filled from the agent's own tools, so record numbers, programs and figures
come from BigQuery. The memo and chat come from the ADK agent. Names, phone, unit and
docket numbers are not sent to the model.
"""

import asyncio
import html
import os
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

from dotenv import load_dotenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(ROOT, "agent", ".env"))
sys.path.insert(0, ROOT)

from google.adk.agents.run_config import RunConfig  # noqa: E402
from google.adk.runners import InMemoryRunner  # noqa: E402
from google.genai import types  # noqa: E402

from agent.agent import root_agent  # noqa: E402
from agent.search import search_complaints  # noqa: E402
from agent.tools import (  # noqa: E402
    check_relief_programs,
    draft_311_inspection_request,
    get_neighborhood_context,
    get_statutes,
)

# One event loop for the life of the server: the agent's MCP session is tied to it.
_loop = asyncio.new_event_loop()
threading.Thread(target=_loop.run_forever, daemon=True).start()
_runner = InMemoryRunner(agent=root_agent, app_name="console")
_sessions: dict[str, str] = {}


def _facts(case: dict) -> str:
    return (
        f"Tenant on the {case['block_address']}. "
        f"Nonpayment hearing date {case['court_date']}. "
        f"Household of {case['household_size']}, income ${case['household_income']:,.0f} a year. "
        f"The tenant reports: {_problem(case)}"
    )


def _problem(case: dict) -> str:
    reported = ", ".join(
        a.replace("_", " ").lower() for a in case.get("allegations", [])
        if a != "NONPAYMENT_EVICTION")
    story = case.get("intake_narrative", "").split("TRANSLATED INTAKE (English):")[-1]
    return f"{reported}. {story.strip()}"[:700]


async def _ask(case_id: str, text: str) -> str:
    if case_id not in _sessions:
        session = await _runner.session_service.create_session(
            app_name="console", user_id="paralegal")
        _sessions[case_id] = session.id
    answer = ""
    async for event in _runner.run_async(
        user_id="paralegal",
        session_id=_sessions[case_id],
        new_message=types.Content(role="user", parts=[types.Part(text=text)]),
        run_config=RunConfig(max_llm_calls=12),
    ):
        if event.is_final_response() and event.content and event.content.parts:
            answer = "".join(p.text or "" for p in event.content.parts if not p.thought)
    return re.sub(r"\*\*|^#+ ", "", answer, flags=re.M).strip()


def _agent(case_id: str, text: str) -> str:
    future = asyncio.run_coroutine_threadsafe(_ask(case_id, text), _loop)
    try:
        return future.result(timeout=150) or "The agent returned no answer. Please try again."
    except Exception as exc:  # noqa: BLE001
        future.cancel()
        return f"The agent could not answer ({type(exc).__name__}). Please try again."


def chat(case: dict, message: str) -> str:
    if case["case_id"] not in _sessions:
        message = f"{_facts(case)}\n\nQuestion: {message}"
    return _agent(case["case_id"], message)


def research(case: dict) -> tuple[dict, str]:
    """Return the brief in the shape the page renders, plus an opening chat message."""
    block = case["block_address"]
    _sessions.pop(case["case_id"], None)
    with ThreadPoolExecutor() as pool:
        search = pool.submit(search_complaints, _problem(case), block)
        statutes = pool.submit(get_statutes)
        hood = pool.submit(get_neighborhood_context, block)
        memo = pool.submit(_agent, case["case_id"], f"{_facts(case)}\n\nDraft the brief.")
        search, statutes, hood = search.result(), statutes.result(), hood.result()
        matches = search.get("matches", [])
        relief = check_relief_programs(
            int(case["household_size"]), int(case["household_income"]),
            case["court_date"], bool(matches))
        memo = memo.result()

    e = lambda value: html.escape(str(value))  # the page inserts these as HTML  # noqa: E731
    failed = [name for name, result in (("records", search), ("statutes", statutes),
                                        ("programs", relief), ("neighborhood", hood))
              if result.get("status") == "error"]
    tract = hood.get("tract") if hood.get("status") == "ok" else None
    caveat = [
        "A 100-block record does not show which building or unit is affected.",
        "'Open' is as of the data snapshot. Eviction filing figures are modeled estimates.",
        "Statute and program text are unverified dataset summaries.",
    ]
    if not matches:
        caveat.insert(0, "No open city record was found on this block. That does not show "
                         "the condition is absent.")
    if failed:
        caveat.insert(0, f"COULD NOT CHECK: {', '.join(failed)}.")

    draft_311 = None
    if not matches:
        first_allegation = (case.get("allegations", ["habitability_defect"])[0]
                            .lower().replace("no_", "").replace("_", " "))
        draft_res = draft_311_inspection_request(
            block_address=case.get("block_address", block),
            hazard_category=first_allegation,
            narrative_details=_problem(case),
            affected_rooms="living areas / apartment",
        )
        if draft_res.get("status") == "ok":
            draft_311 = draft_res

    brief = {
        "status": "ok",
        "draft_311": draft_311,
        "corroborating_records": [
            {"request_id": e(r["request_id"]), "block": e(r["block_address"]),
             "class": e(r["inspection_status"]), "status": e(r["inspection_status"]),
             "description": e(r["complaint_narrative"])} for r in matches],
        "excluded_records": [
            {"request_id": e(r["request_id"]),
             "reason": e(r["excluded_because"]
                         + (" (planted test case)" if r["planted_test_case"] else ""))}
            for r in search.get("excluded_citywide", [])],
        "statutes": [
            {"citation": e(s["code_citation"]), "title": e(s["ordinance_title"]),
             "summary": e(s["summary"] + (f" CAUTION: {s['caution']}" if "caution" in s else ""))}
            for s in statutes.get("statutes", [])],
        "relief_programs": [
            {"name": e(p["program_name"]),
             "status": "Possible" if p["screen"] == "possible" else "Over income cap",
             "match_badge": "", "action": "",
             "requirements": e("To confirm: " + "; ".join(p["to_confirm"]))}
            for p in relief.get("programs", [])],
        "neighborhood_context": {
            "tract": e(tract["census_tract_geoid"]) if tract else "Not found",
            "severe_rent_burden_pct": f"{tract['severe_burden_pct']}%" if tract else "n/a",
            "modeled_annual_eviction_filings":
                f"{tract['modeled_annual_filings']} (modeled)" if tract else "n/a",
        },
        "evidentiary_caveat": "\n".join(caveat),
        "draft_memo": memo,
    }
    greeting = (
        f"Research complete for {block}: {len(matches)} open residential record(s) found. "
        "Ask me about the evidence, the exclusions or the draft."
    )
    return brief, greeting
