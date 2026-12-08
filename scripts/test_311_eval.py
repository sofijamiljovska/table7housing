#!/usr/bin/env python3
"""Automated evaluator for CASE-06 (Unreported Habitability Hazard & 311 Drafter)."""

import json
import sys
from pathlib import Path

from agent.tools import draft_311_inspection_request


def run_eval() -> int:
    benchmark_path = Path("data/golden_eval_benchmark.json")
    if not benchmark_path.exists():
        print(f"Error: {benchmark_path} not found.")
        return 1

    with open(benchmark_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    case_06 = next((c for c in data["test_cases"] if c["case_id"] == "CASE-06-UNREPORTED-HAZARD-311-DRAFTER"), None)
    if not case_06:
        print("Error: CASE-06 not found in benchmark.")
        return 1

    print("==================================================================")
    print(f"EVALUATING: {case_06['case_id']} - {case_06['scenario_name']}")
    print("==================================================================")
    print(f"Prompt: {case_06['input_prompt']}\n")

    # Run tool
    result = draft_311_inspection_request(
        block_address="1400 block of Amsterdam Avenue",
        hazard_category="heat",
        narrative_details="Radiators completely cold for 4 days in freezing weather, landlord ignoring texts",
        indoor_temp_f=50,
        landlord_notified_date="2026-12-04",
    )

    # Validate against ground truth expectations
    gt = case_06["ground_truth"]["key_outputs"]

    checks = [
        ("Status is OK", result.get("status") == "ok"),
        ("Violation Class is Class C (Immediately Hazardous)", "Class C" in result.get("violation_classification", "")),
        ("Emergency priority flagged", result.get("is_emergency_priority") is True),
        ("Statutory mandate cited (§ 27-2029)", "27-2029" in result.get("statutory_mandate", "")),
        ("311 dispatch script generated with address and temp", "1400 block" in result.get("official_311_submission_script", "") and "50°F" in result.get("official_311_submission_script", "")),
        ("Evidence checklist includes daily room temp log", any("Room Temperature Log" in item for item in result.get("tenant_evidence_checklist", []))),
        ("Evidence checklist includes photo/video evidence", any("Photographic & Video" in item for item in result.get("tenant_evidence_checklist", []))),
        ("Evidence checklist includes written notice archive", any("Written Notice" in item for item in result.get("tenant_evidence_checklist", []))),
        ("Zero-record relief guidance present", "requires_open_habitability_case = False" in result.get("zero_record_relief_guidance", "")),
    ]

    all_passed = True
    for desc, passed in checks:
        mark = "✅ PASS" if passed else "❌ FAIL"
        print(f"  {mark} | {desc}")
        if not passed:
            all_passed = False

    print("------------------------------------------------------------------")
    if all_passed:
        print("RESULT: ALL 9 EVALUATION CRITERIA PASSED! (Score: 100%)\n")
        return 0
    else:
        print("RESULT: ONE OR MORE EVALUATION CHECKS FAILED.\n")
        return 1


if __name__ == "__main__":
    sys.exit(run_eval())
