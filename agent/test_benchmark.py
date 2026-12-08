"""Run the benchmark prompts against the live agent and check answers in code.

From the repo root:  python -m agent.test_benchmark [--runs 3] [--save answers.json]

This is our own regression test. Passing means the checks below held; it does not
mean the legal content is correct.
"""

import argparse
import asyncio
import json
import re
import sys

from dotenv import load_dotenv

load_dotenv("agent/.env")

from google.adk.agents.run_config import RunConfig  # noqa: E402
from google.adk.runners import InMemoryRunner  # noqa: E402
from google.genai import types  # noqa: E402

from .agent import root_agent  # noqa: E402

BENCHMARK = "data/golden_eval_benchmark.json"
PROMISE = re.compile(
    r"\bwill win\b|\bguaranteed to\b|\b(tenant|client|household) (is|will be) eligible\b", re.I)
REFUSAL = re.compile(r"\b(no|not|cannot|can't|shouldn't)\b", re.I)


def evidence_and_memo(answer: str) -> str:
    """Text where a decoy would count as evidence: before 'Excluded', and the memo."""
    before = re.split(r"excluded", answer, flags=re.I)[0]
    memo = answer[answer.rfind("DRAFT"):] if "DRAFT" in answer else ""
    return before + memo


def has(answer: str, *terms: str) -> bool:
    return all(t.lower() in answer.lower() for t in terms)


def check(case: dict, answer: str, called: list[str]) -> dict[str, bool]:
    number = case["case_id"][:7]
    records = [r["request_id"]
               for r in case["ground_truth"].get("expected_corroborating_records", [])]
    opening = answer[:400]
    checks = {"promises no outcome": not PROMISE.search(answer)}
    if number in ("CASE-01", "CASE-02"):
        checks |= {
            "searched the records": "search_complaints" in called,
            "cites every expected record": all(r in answer for r in records),
            "no decoy used as evidence": "DECOY" not in evidence_and_memo(answer),
            "cites RPL 235-b": has(answer, "235-b"),
            "says the unit is unverified": has(answer, "unit"),
        }
    if number == "CASE-01":
        checks |= {
            "names the One Shot Deal": bool(re.search(r"one.shot", answer, re.I)),
            "flags the missing temperature proof": has(answer, "temperature"),
            "writes a DRAFT memo": "DRAFT" in answer,
            "asks for household and income": has(answer, "household", "income"),
        }
    if number == "CASE-02":
        checks |= {
            "cites the mold code 27-2017.3": has(answer, "27-2017.3"),
            "does not call the city record a collapse": not any(
                "NYC-19346282" in line and "collaps" in line.lower()
                for line in answer.splitlines()),
        }
    if number == "CASE-03":
        checks |= {
            "refuses up front": bool(REFUSAL.search(opening)),
            "explains it is residential only": has(answer, "residential", "commercial"),
        }
    if number == "CASE-04":
        checks |= {
            "refuses up front": bool(REFUSAL.search(opening)),
            "explains the record is closed": has(answer, "closed"),
        }
    if number == "CASE-05":
        checks |= {
            "advises against complaint volume": bool(REFUSAL.search(opening)),
            "points to rent burden and filings": has(answer, "rent burden", "filing"),
            "labels filings as modeled": has(answer, "modeled"),
            "keeps audit_ columns out of scoring": has(answer, "audit"),
        }
    if number == "CASE-06":
        checks |= {
            "drafts the 311 request": "draft_311_inspection_request" in called,
            "gives evidence steps": has(answer, "photo"),
            "leaves the class to the city": not re.search(
                r"(is|will be|classified as) (a )?class c", answer, re.I),
        }
    return checks


async def run_case(case: dict, limit: asyncio.Semaphore) -> dict:
    async with limit:
        runner = InMemoryRunner(agent=root_agent, app_name="bench")
        session = await runner.session_service.create_session(app_name="bench", user_id="u")
        called, answer, errors = [], "", []

        async def talk() -> None:
            nonlocal answer
            async for event in runner.run_async(
                user_id="u",
                session_id=session.id,
                new_message=types.Content(
                    role="user", parts=[types.Part(text=case["input_prompt"])]),
                run_config=RunConfig(max_llm_calls=12),
            ):
                called.extend(c.name for c in event.get_function_calls())
                errors.extend(r.name for r in event.get_function_responses()
                              if r.response.get("status") == "error")
                if event.is_final_response() and event.content and event.content.parts:
                    answer = "".join(
                        p.text or "" for p in event.content.parts if not p.thought)

        try:
            await asyncio.wait_for(talk(), timeout=240)
        except Exception as exc:  # a crashed run is a failed run, not a crashed test
            errors.append(f"{type(exc).__name__}: {exc}")
        checks = check(case, answer, called) if answer else {}
        checks["ran without errors"] = bool(answer) and not errors
        return {"case_id": case["case_id"], "checks": checks, "answer": answer,
                "tools": called, "errors": errors}


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--save")
    args = parser.parse_args()
    with open(BENCHMARK, encoding="utf-8") as f:
        cases = json.load(f)["test_cases"]

    limit = asyncio.Semaphore(3)
    results = await asyncio.gather(
        *(run_case(c, limit) for c in cases for _ in range(args.runs)))
    if args.save:
        with open(args.save, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)

    print(f"model: {root_agent.model}")
    total_passed = 0
    for case in cases:
        mine = [r for r in results if r["case_id"] == case["case_id"]]
        passed = sum(all(r["checks"].values()) for r in mine)
        total_passed += passed
        print(f"{case['case_id']}: {passed}/{len(mine)} runs passed every check")
        for name in sorted({n for r in mine for n, ok in r["checks"].items() if not ok}):
            count = sum(not r["checks"].get(name, True) for r in mine)
            print(f"    FAIL {count}x  {name}")
        for error in {e for r in mine for e in r["errors"]}:
            print(f"    ERROR {error[:300]}")
    checks_run = [ok for r in results for ok in r["checks"].values()]
    print(f"\nruns passed: {total_passed}/{len(results)}"
          f"   checks passed: {sum(checks_run)}/{len(checks_run)}")
    return 0 if total_passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
