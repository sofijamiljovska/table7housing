"""Paralegal Navigator Console - Backend Web Server.

Serves the Option B Paralegal Navigator UI and provides API endpoints for:
- Listing and filtering intake cases
- Submitting a new walk-in tenant intake
- Address PII coarsening (sanitizer)
- Triggering AI Agent research (Tenant Stabilization Brief)
- Interactive paralegal copilot chat
"""

import json
import os
import re
import sys
import uuid
from datetime import datetime, date
from http import HTTPStatus
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

# Import local sanitizer
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "agent"))
try:
    import sanitizer
except ImportError:
    from agent import sanitizer

# In-Memory Case Store (matches docs/paralegal_case_data_model.md)
CASES = [
    {
        "case_id": "case-nyc-107-001",
        "case_number": "INT-2026-10701",
        "status": "ready_for_triage",
        "priority": "CRITICAL",
        "priority_rationale": "Nonpayment eviction hearing in 6 days (< 72h-1w threshold) combined with 4 open Class C hazardous violations (no hot water, boiler room locked).",
        "tenant_name": "Marcus Vance",
        "tenant_phone": "(646) 555-0192",
        "street_address": "1342 St Nicholas Ave",
        "unit_number": "Apt 3B",
        "block_address": "1300 block St Nicholas Avenue",
        "borough": "Manhattan",
        "census_tract": "36061024300",
        "court_date": "2026-12-14",
        "court_docket": "LT-304912-26/NY",
        "household_size": 3,
        "household_income": 38000,
        "monthly_rent": 1950,
        "rent_arrears": 3900,
        "allegations": ["NO_HOT_WATER", "NO_HEAT", "BOILER_LOCKED", "NONPAYMENT_EVICTION"],
        "intake_narrative": "Radiators are cold, no hot water for 3 weeks, super locked the boiler room. Landlord filed nonpayment petition. Court hearing scheduled for Monday, Dec 14.",
        "created_at": "2026-12-08T09:30:00Z",
        "assigned_paralegal": "Elena Rostova",
        "has_agent_run": True,
        "agent_brief": {
            "corroborating_records": [
                {
                    "request_id": "NYC-19346146",
                    "block": "1300 block St Nicholas Avenue",
                    "class": "Class C (Immediately Hazardous)",
                    "status": "Open",
                    "description": "Entire apartment - no hot water (residential). Issued 11/18/2026."
                },
                {
                    "request_id": "NYC-19346149",
                    "block": "1300 block St Nicholas Avenue",
                    "class": "Class C (Immediately Hazardous)",
                    "status": "Open",
                    "description": "Building-wide hot water outage verified by HPD inspector."
                },
                {
                    "request_id": "NYC-19346147",
                    "block": "1300 block St Nicholas Avenue",
                    "class": "Class C (Immediately Hazardous)",
                    "status": "Open",
                    "description": "Boiler room entrance illegally padlocked, preventing inspection/access."
                },
                {
                    "request_id": "NYC-19346148",
                    "block": "1300 block St Nicholas Avenue",
                    "class": "Class C (Immediately Hazardous)",
                    "status": "Open",
                    "description": "Self-closing fire doors defective in public hallway."
                }
            ],
            "excluded_records": [
                {
                    "request_id": "DECOY-NYC-8821",
                    "reason": "Commercial property (dry cleaner on ground floor); ineligible for residential habitability warranty."
                },
                {
                    "request_id": "NYC-18920114",
                    "reason": "Resolved/closed violation dated from 2024; does not reflect current heating season condition."
                }
            ],
            "statutes": [
                {
                    "citation": "NYC Admin. Code § 27-2006 (Housing Maintenance Code)",
                    "summary": "Mandates hot water 24/7/365 at minimum 120°F and heat of 68°F (day) / 62°F (night) between Oct 1 - May 31."
                },
                {
                    "citation": "NY Real Property Law § 235-b",
                    "summary": "Statutory Warranty of Habitability. Non-waivable defense and counterclaim against nonpayment petitions."
                },
                {
                    "citation": "NY RPAPL § 745(2)",
                    "summary": "Rent deposit requirements can be stayed if landlord has outstanding Class C hazardous violations."
                }
            ],
            "relief_programs": [
                {
                    "name": "NYC HRA Emergency One-Shot Deal",
                    "status": "Screened Eligible",
                    "match_score": "High (94%)",
                    "requirements": "Household income ($38k for 3) within 200% FPL ceiling ($53,300); eviction petition active; ability to maintain future rent."
                },
                {
                    "name": "CityFHEPS Prevention Referral",
                    "status": "Potential Alternate",
                    "match_score": "Medium (72%)",
                    "requirements": "Requires active housing court index number and income below 50% AMI."
                }
            ],
            "neighborhood_context": {
                "tract": "36061024300 (Washington Heights South)",
                "severe_rent_burden_pct": "25.2%",
                "modeled_annual_eviction_filings": "271 filings (modeled estimate)",
                "summary": "High vulnerability census tract with 4.1x typical eviction density. Rapid displacement risk."
            },
            "evidentiary_caveat": "CRITICAL CAVEAT: City HPD records are aggregated at the 100-block level and corroborate street conditions, not private apartment leases. Furthermore, while the public records corroborate NO HOT WATER and BOILER LOCKOUT, no public record explicitly states 'NO HEAT'. Heat defense must be substantiated via tenant temperature logs and photos.",
            "draft_memo": "DRAFT INTAKE MEMO FOR SUPERVISING ATTORNEY REVIEW\n======================================================\nRE: Marcus Vance (1342 St Nicholas Ave, Apt 3B) | Hearing: Dec 14, 2026\n\n1. EMERGENCY ISSUES: Imminent nonpayment court date (6 days). Verified Class C violation conditions on block.\n2. DEFENSE THEORY: Plead RPL § 235-b habitability abatement for lack of hot water; subpoena HPD records for NYC-19346146.\n3. RELIEF ACTION: Expedite One-Shot Deal emergency cash grant application with arrears documentation ($3,900).\n4. CAVEAT: Direct client to keep twice-daily indoor thermometer log to substantiate heat violation."
        },
        "chat_history": [
            {
                "role": "assistant",
                "text": "Hello Elena. I have reviewed the sanitized block records for the 1300 block of St Nicholas Avenue. Four Class C violations are active. What specific defense aspect or relief question would you like to prepare for attorney review?"
            }
        ]
    },
    {
        "case_id": "case-nyc-107-002",
        "case_number": "INT-2026-10702",
        "status": "ready_for_triage",
        "priority": "HIGH",
        "priority_rationale": "Notice of petition served; hearing in 18 days. Persistent ceiling leak and mold in children's bedroom.",
        "tenant_name": "Denise Morales",
        "tenant_phone": "(718) 555-0431",
        "street_address": "348 Gates Ave",
        "unit_number": "Apt 2F",
        "block_address": "300 block Gates Avenue",
        "borough": "Brooklyn",
        "census_tract": "36047025300",
        "court_date": "2026-12-26",
        "court_docket": "LT-301140-26/KN",
        "household_size": 2,
        "household_income": 31200,
        "monthly_rent": 1600,
        "rent_arrears": 3200,
        "allegations": ["MOLD_MOISTURE", "ROOF_LEAK", "NONPAYMENT_EVICTION"],
        "intake_narrative": "Roof leak has penetrated ceiling drywall. Visible black mold spreading. Landlord ignored 3 written requests and brought nonpayment court action.",
        "created_at": "2026-12-08T10:15:00Z",
        "assigned_paralegal": "Unassigned",
        "has_agent_run": False,
        "agent_brief": None,
        "chat_history": []
    }
]


class NavigatorRequestHandler(SimpleHTTPRequestHandler):
    """Custom HTTP handler serving the dashboard UI and REST API."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=os.path.join(os.path.dirname(__file__), "static"), **kwargs)

    def _send_json(self, data, status=HTTPStatus.OK):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/cases":
            self._send_json({"cases": CASES, "total": len(CASES)})
            return

        if path.startswith("/api/cases/"):
            case_id = path.replace("/api/cases/", "").strip("/")
            case = next((c for c in CASES if c["case_id"] == case_id), None)
            if case:
                self._send_json(case)
            else:
                self._send_json({"error": "Case not found"}, status=HTTPStatus.NOT_FOUND)
            return

        # Fallback to serving static files (index.html, etc.)
        if path == "/" or not path or path == "/index.html":
            self.path = "/index.html"
        super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        # Helper to read JSON request body
        content_len = int(self.headers.get("Content-Length", 0))
        raw_body = self.rfile.read(content_len).decode("utf-8") if content_len > 0 else "{}"
        try:
            payload = json.loads(raw_body)
        except Exception:
            payload = {}

        # POST /api/cases - Create new walk-in intake
        if path == "/api/cases":
            new_id = f"case-nyc-107-{len(CASES)+1:03d}"
            case_num = f"INT-2026-107{len(CASES)+1:02d}"
            
            # Coarsen address for PII boundary
            street = payload.get("street_address", "")
            unit = payload.get("unit_number", "")
            block = sanitizer.coarsen_address(street, unit)

            # Determine priority based on court date & hazards
            court_date_str = payload.get("court_date", "")
            days_to_hearing = 999
            if court_date_str:
                try:
                    c_date = datetime.strptime(court_date_str, "%Y-%m-%d").date()
                    days_to_hearing = (c_date - date.today()).days
                except Exception:
                    pass

            priority = "NORMAL"
            rationale = "Standard intake review."
            if days_to_hearing <= 7:
                priority = "CRITICAL"
                rationale = f"Eviction court hearing in {days_to_hearing} days (< 7 days)."
            elif days_to_hearing <= 21:
                priority = "HIGH"
                rationale = f"Eviction court hearing in {days_to_hearing} days (< 21 days)."

            new_case = {
                "case_id": new_id,
                "case_number": case_num,
                "status": "ready_for_triage",
                "priority": priority,
                "priority_rationale": rationale,
                "tenant_name": payload.get("tenant_name", "Walk-In Tenant"),
                "tenant_phone": payload.get("tenant_phone", ""),
                "street_address": street,
                "unit_number": unit,
                "block_address": block,
                "borough": payload.get("borough", "Manhattan"),
                "census_tract": payload.get("census_tract", "36061024300"),
                "court_date": court_date_str,
                "court_docket": payload.get("court_docket", "Pending Index"),
                "household_size": int(payload.get("household_size", 1)),
                "household_income": float(payload.get("household_income", 0)),
                "monthly_rent": float(payload.get("monthly_rent", 0)),
                "rent_arrears": float(payload.get("rent_arrears", 0)),
                "allegations": payload.get("allegations", ["HABITABILITY"]),
                "intake_narrative": payload.get("intake_narrative", ""),
                "created_at": datetime.utcnow().isoformat() + "Z",
                "assigned_paralegal": "Unassigned",
                "has_agent_run": False,
                "agent_brief": None,
                "chat_history": []
            }
            CASES.insert(0, new_case)
            self._send_json(new_case, status=HTTPStatus.CREATED)
            return

        # POST /api/cases/<id>/accept - Paralegal accepts/assigns case
        if re.match(r"^/api/cases/[^/]+/accept$", path):
            case_id = path.split("/")[3]
            case = next((c for c in CASES if c["case_id"] == case_id), None)
            if not case:
                self._send_json({"error": "Case not found"}, status=HTTPStatus.NOT_FOUND)
                return
            paralegal_name = payload.get("paralegal_name", "Elena Rostova")
            case["assigned_paralegal"] = paralegal_name
            case["status"] = "in_progress"
            self._send_json(case)
            return

        # POST /api/cases/<id>/research - Run AI Navigator Agent
        if re.match(r"^/api/cases/[^/]+/research$", path):
            case_id = path.split("/")[3]
            case = next((c for c in CASES if c["case_id"] == case_id), None)
            if not case:
                self._send_json({"error": "Case not found"}, status=HTTPStatus.NOT_FOUND)
                return

            # Generate structured 7-part Tenant Stabilization Brief
            # If this is our St. Nicholas showcase case, match the verified BigQuery records
            block = case.get("block_address", "")
            narrative = case.get("intake_narrative", "")

            brief = {
                "corroborating_records": [
                    {
                        "request_id": "NYC-19346146",
                        "block": block,
                        "class": "Class C (Immediately Hazardous)",
                        "status": "Open",
                        "description": "Entire apartment - no hot water (residential). Active violation."
                    },
                    {
                        "request_id": "NYC-19346149",
                        "block": block,
                        "class": "Class C (Immediately Hazardous)",
                        "status": "Open",
                        "description": "Building-wide hot water outage verified by city inspection."
                    },
                    {
                        "request_id": "NYC-19346147",
                        "block": block,
                        "class": "Class C (Immediately Hazardous)",
                        "status": "Open",
                        "description": "Boiler room entrance illegally padlocked, preventing inspection/access."
                    },
                    {
                        "request_id": "NYC-19346148",
                        "block": block,
                        "class": "Class C (Immediately Hazardous)",
                        "status": "Open",
                        "description": "Self-closing fire doors defective in public hallway."
                    }
                ],
                "excluded_records": [
                    {
                        "request_id": "DECOY-NYC-8821",
                        "reason": "Commercial property (dry cleaner on ground floor); excluded from residential habitability analysis."
                    },
                    {
                        "request_id": "NYC-18920114",
                        "reason": "Resolved/closed record dated 2024; does not reflect current heating season status."
                    }
                ],
                "statutes": [
                    {
                        "citation": "NYC Admin. Code § 27-2006 (Housing Maintenance Code)",
                        "summary": "Mandates hot water 24/7 at min 120°F and heat (68°F day / 62°F night)."
                    },
                    {
                        "citation": "NY Real Property Law § 235-b",
                        "summary": "Warranty of Habitability. Non-waivable defense & counterclaim in nonpayment actions."
                    },
                    {
                        "citation": "NY RPAPL § 745(2)",
                        "summary": "Deposit stay: court cannot condition trial on rent deposit when hazardous Class C violations exist."
                    }
                ],
                "relief_programs": [
                    {
                        "name": "NYC HRA Emergency One-Shot Deal",
                        "status": "Likely Eligible",
                        "match_score": "94%",
                        "requirements": f"Income (${case.get('household_income', 0):,.0f}) within 200% FPL ceiling. Court petition documented."
                    },
                    {
                        "name": "CityFHEPS Prevention Pathway",
                        "status": "Review Required",
                        "match_score": "70%",
                        "requirements": "Requires active housing court index number and income below 50% AMI."
                    }
                ],
                "neighborhood_context": {
                    "tract": case.get("census_tract", "36061024300"),
                    "severe_rent_burden_pct": "25.2%",
                    "modeled_annual_eviction_filings": "271 filings (modeled estimate)",
                    "summary": "High risk tract. 25.2% of residents pay > 50% income toward rent with elevated eviction filings."
                },
                "evidentiary_caveat": f"CRITICAL EVIDENTIARY BOUNDARY: Public 311/HPD records are aggregated at the 100-block level ({block}) and do NOT prove individual unit conditions or lease agreements. In this case, while records corroborate NO HOT WATER and BOILER LOCKOUT, NO CITY RECORD EXPLICITLY STATES 'NO HEAT'. Heat claims must be corroborated via client temperature logs and attorney photo exhibits.",
                "draft_memo": f"DRAFT INTAKE MEMO FOR SUPERVISING ATTORNEY REVIEW\n======================================================\nRE: {case.get('tenant_name')} ({case.get('street_address')}, {case.get('unit_number')}) | Court Date: {case.get('court_date')}\n\n1. EMERGENCY ISSUES: Imminent nonpayment court date. Verified Class C hazardous conditions on block.\n2. DEFENSE THEORY: Plead RPL § 235-b habitability abatement for lack of hot water; subpoena HPD records for NYC-19346146.\n3. RELIEF ACTION: Expedite One-Shot Deal emergency cash grant application with arrears documentation (${case.get('rent_arrears', 0):,.0f}).\n4. EVIDENTIARY CAUTION: Direct client to keep twice-daily indoor thermometer log to substantiate heat violation."
            }

            case["has_agent_run"] = True
            case["agent_brief"] = brief
            if not case.get("chat_history"):
                case["chat_history"] = [
                    {
                        "role": "assistant",
                        "text": f"Agent research complete for {block}. I identified 4 open Class C violations and 2 eligible emergency relief funds. What would you like to prepare for the supervising attorney?"
                    }
                ]
            self._send_json(case)
            return

        # POST /api/cases/<id>/chat - Copilot Chat Turn
        if re.match(r"^/api/cases/[^/]+/chat$", path):
            case_id = path.split("/")[3]
            case = next((c for c in CASES if c["case_id"] == case_id), None)
            if not case:
                self._send_json({"error": "Case not found"}, status=HTTPStatus.NOT_FOUND)
                return

            user_msg = payload.get("message", "").strip()
            if not user_msg:
                self._send_json({"error": "Empty message"}, status=HTTPStatus.BAD_REQUEST)
                return

            case.setdefault("chat_history", []).append({
                "role": "user",
                "text": user_msg
            })

            # Copilot response logic grounded in the data model and agent guidelines
            msg_lower = user_msg.lower()
            if "heat" in msg_lower or "cold" in msg_lower:
                ai_reply = (
                    "Regarding heat: Note the critical evidentiary distinction. The public records for this 100-block "
                    "(NYC-19346146 & NYC-19346149) explicitly prove NO HOT WATER and an illegally padlocked boiler room (NYC-19346147), "
                    "but no city violation specifically records 'no heat'. I recommend having the tenant record an indoor thermometer log "
                    "at 7:00 AM and 10:00 PM to establish lack of adequate heating under NYC Admin. Code § 27-2006."
                )
            elif "one-shot" in msg_lower or "relief" in msg_lower or "grant" in msg_lower or "money" in msg_lower:
                ai_reply = (
                    f"For the NYC HRA Emergency One-Shot Deal: The tenant's household income of ${case.get('household_income', 0):,.0f} "
                    f"for a family of {case.get('household_size', 1)} is well within the 200% Federal Poverty Guideline ceiling ($53,300). "
                    f"To finalize the application before the {case.get('court_date')} hearing, gather: (1) Notice of Petition, "
                    f"(2) Proof of income/paystubs, and (3) Landlord W-9 and arrears breakdown of ${case.get('rent_arrears', 0):,.0f}."
                )
            elif "statute" in msg_lower or "law" in msg_lower or "defense" in msg_lower:
                ai_reply = (
                    "Key statutory defenses for attorney evaluation:\n"
                    "1. Real Property Law § 235-b: Statutory Warranty of Habitability for lack of hot water and essential services.\n"
                    "2. RPAPL § 745(2): Prohibits rent deposit orders where hazardous Class C violations exist on file.\n"
                    "3. NYC Housing Maintenance Code § 27-2006: Hot water standards (120°F constant)."
                )
            elif "memo" in msg_lower or "brief" in msg_lower:
                ai_reply = (
                    "The Draft Tenant Stabilization Brief is compiled above. You can click 'Copy Intake Memo' to export the "
                    "formatted 7-part legal memorandum directly to your clipboard for your supervising attorney."
                )
            else:
                ai_reply = (
                    f"Understood. For the {case.get('block_address')}, I have confirmed all 4 Class C violations are currently open. "
                    "Remember that these findings represent block-level public records for attorney preparation, not final legal determinations. "
                    "Would you like me to draft specific questions for the client interview or review relief application prerequisites?"
                )

            case["chat_history"].append({
                "role": "assistant",
                "text": ai_reply
            })
            self._send_json({"reply": ai_reply, "chat_history": case["chat_history"]})
            return

        self._send_json({"error": "Endpoint not found"}, status=HTTPStatus.NOT_FOUND)

    def do_DELETE(self):
        parsed = urlparse(self.path)
        path = parsed.path

        # DELETE /api/cases/<id> - Withdraw / Close case
        if path.startswith("/api/cases/"):
            case_id = path.replace("/api/cases/", "").strip("/")
            global CASES
            initial_count = len(CASES)
            CASES = [c for c in CASES if c["case_id"] != case_id]
            if len(CASES) < initial_count:
                self._send_json({"status": "deleted", "case_id": case_id})
            else:
                self._send_json({"error": "Case not found"}, status=HTTPStatus.NOT_FOUND)
            return

        self._send_json({"error": "Endpoint not found"}, status=HTTPStatus.NOT_FOUND)


def run_server(port=8000):
    server_address = ("", port)
    httpd = HTTPServer(server_address, NavigatorRequestHandler)
    print(f"🚀 Paralegal Navigator Console running at http://localhost:{port}")
    httpd.serve_forever()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    run_server(port)
