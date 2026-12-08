"""Offline checks for the 311 drafting tool. Run: python -m agent.test_311_drafter"""

import sys

from .tools import draft_311_inspection_request

result = draft_311_inspection_request(
    "1400 block Amsterdam Avenue", "heat", "Radiators cold for 4 days", indoor_temp_f=50)
checks = {
    "returns a draft": result["status"] == "ok" and "DRAFT 311" in result["request_draft"],
    "states no violation class": "class c" not in str(result).lower(),
    "leaves the decision to the city": "HPD" in result["city_caveat"],
    "asks for temperature readings": any("temperature" in i for i in result["tenant_evidence_checklist"]),
    "rejects empty input": draft_311_inspection_request("", "heat", "")["status"] == "error",
}
for name, passed in checks.items():
    print(f"{'PASS' if passed else 'FAIL'}  {name}")
sys.exit(0 if all(checks.values()) else 1)
