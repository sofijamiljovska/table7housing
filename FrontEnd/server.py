"""Paralegal Navigator Console - Full Robust Backend Web Server.

Serves the Option B Paralegal Navigator UI and provides reliable API endpoints:
- GET /api/cases: Returns all intake cases in queue
- POST /api/cases: Submits a new walk-in tenant intake
- POST /api/cases/<id>/accept: Assigns intake to paralegal
- POST /api/cases/<id>/research: Runs agent research & generates 7-part brief
- POST /api/cases/<id>/chat: Interacts with Navigator Agent Copilot
- DELETE /api/cases/<id>: Withdraws/deletes intake from queue
- POST /api/validate-address: Google Address Validation for intake addresses
- GET /api/cases/<id>/streetview/meta: Street View coverage for the case address
- GET /api/cases/<id>/streetview.jpg: Server-proxied Street View Static image
"""

import json
import os
import re
import sys
from datetime import datetime, date, timedelta
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

# Ensure local imports work reliably
repo_root = os.path.dirname(os.path.abspath(__file__))
if repo_root not in sys.path:
    sys.path.insert(0, repo_root)

from sanitizer import coarsen_address
try:
    import live
except Exception as _e:
    live = None
    print(f"Warning: live agent bridge not loaded ({_e}). Running in mock/offline mode.")

try:
    from agent.tools import draft_311_inspection_request
except Exception as _te:
    draft_311_inspection_request = None
    print(f"Warning: draft_311 tool not loaded ({_te}).")

import maps

# Street View JPEG bytes per case_id, kept out of the case JSON.
STREETVIEW_CACHE = {}

# Load active NYC complaints from municipal dataset
def load_complaints_data():
    parquet_path = os.path.join(repo_root, "..", "data", "municipal_311_housing_complaints.parquet")
    if os.path.exists(parquet_path):
        try:
            import pandas as pd
            df = pd.read_parquet(parquet_path)
            ny_open = df[(df["metro_area"] == "New York") & (df["property_type"] == "Residential") & (df["closed_date"].isna())]
            records = []
            for _, r in ny_open.iterrows():
                raw_type = str(r["raw_complaint_type"])
                viol_class = "Class C" if "CLASS C" in raw_type else ("Class B" if "CLASS B" in raw_type else "Class A")
                records.append({
                    "request_id": r["request_id"],
                    "block_address": r["block_address"],
                    "borough": "Manhattan" if "St Nicholas" in str(r["block_address"]) or "Avon" in str(r["block_address"]) else "NYC",
                    "census_tract_geoid": str(r["census_tract_geoid"]),
                    "raw_complaint_type": raw_type,
                    "violation_class": viol_class,
                    "inspection_status": r["inspection_status"],
                    "complaint_narrative": r["complaint_narrative"],
                    "created_date": str(r["created_date"]) if r["created_date"] else None,
                    "latitude": float(r["latitude"]) if pd.notna(r["latitude"]) else None,
                    "longitude": float(r["longitude"]) if pd.notna(r["longitude"]) else None,
                })
            return records
        except Exception as e:
            print(f"Error loading complaints: {e}")
    return []

COMPLAINTS_NYC = load_complaints_data()

AUDIT_SUMMARY = {
    "metro_area": "New York",
    "total_tracts": 168,
    "citywide": {
        "tract_count": 168,
        "total_renters": 437111,
        "severe_rent_burden_pct": 25.2,
        "filing_rate_per_100_renters": 8.6,
        "open_311_count": 165,
        "demographics": {
            "hispanic_pct": 36.3,
            "asian_pct": 12.4,
            "black_pct": 29.1,
            "white_pct": 19.8,
            "no_vehicle_pct": 54.1
        }
    },
    "silent_distress": {
        "tract_count": 32,
        "total_renters": 73682,
        "severe_rent_burden_pct": 37.9,
        "filing_rate_per_100_renters": 12.7,
        "open_311_count": 0,
        "demographics": {
            "hispanic_pct": 45.6,
            "asian_pct": 19.1,
            "black_pct": 21.3,
            "white_pct": 12.0,
            "no_vehicle_pct": 62.8
        },
        "description": "32 NYC census tracts experience severe eviction pressure (12.7 filings/100 renters) and high rent burden (37.9%), yet have ZERO open 311 complaints. In these neighborhoods, tenants face language barriers or fear landlord retaliation."
    },
    "tracts_with_311": {
        "tract_count": 38,
        "total_renters": 101409,
        "severe_rent_burden_pct": 28.7,
        "filing_rate_per_100_renters": 11.1,
        "open_311_count": 165,
        "demographics": {
            "hispanic_pct": 55.6,
            "asian_pct": 4.6,
            "black_pct": 27.4,
            "white_pct": 10.1,
            "no_vehicle_pct": 59.4
        }
    },
    "baseline_remaining": {
        "tract_count": 98,
        "total_renters": 262020,
        "severe_rent_burden_pct": 20.3,
        "filing_rate_per_100_renters": 6.5,
        "open_311_count": 0,
        "demographics": {
            "hispanic_pct": 26.2,
            "asian_pct": 13.5,
            "black_pct": 18.7,
            "white_pct": 38.0,
            "no_vehicle_pct": 49.6
        }
    },
    "complaint_classes": {
        "total_nyc_open": len(COMPLAINTS_NYC),
        "class_c_immediately_hazardous": sum(1 for c in COMPLAINTS_NYC if c["violation_class"] == "Class C"),
        "class_b_hazardous": sum(1 for c in COMPLAINTS_NYC if c["violation_class"] == "Class B"),
        "class_a_non_hazardous": sum(1 for c in COMPLAINTS_NYC if c["violation_class"] == "Class A"),
    },
    "responsible_ai_wall": (
        "Strict Fair Housing Guardrail: Demographic attributes (audit_black_share, audit_hispanic_share, "
        "audit_asian_share, audit_white_share) are strictly sequestered for post-hoc administrative audits. "
        "They are NEVER used in search ranking, vector similarity, or agent triage prompts."
    )
}

# Seeded Cases matching Team 107 Washington Heights & NYC Metro scenarios
CASES = [
    {
        "case_id": "case-nyc-107-000",
        "case_number": "INT-2026-10700",
        "status": "ready_for_triage",
        "priority": "CRITICAL",
        "priority_rationale": "Multilingual Spanish phone intake; eviction court hearing in 6 days (< 7 days threshold). 3 weeks without hot water, cold radiators, and locked boiler room.",
        "tenant_name": "Maria Santos",
        "tenant_phone": "(212) 555-0891",
        "street_address": "1340 St Nicholas Ave",
        "unit_number": "Apt 4C",
        "block_address": "1300 block St Nicholas Avenue",
        "borough": "Manhattan",
        "census_tract": "36061026100",
        "court_date": "2026-12-14",
        "court_docket": "LT-304812-26/NY",
        "household_size": 3,
        "household_income": 26400,
        "monthly_rent": 1150,
        "rent_arrears": 2300,
        "allegations": ["NO_HOT_WATER", "NO_HEAT", "BOILER_LOCKED", "NONPAYMENT_EVICTION"],
        "intake_narrative": "TENANT TRANSCRIPT (Spanish): 'Hola buenas tardes, llamo porque tengo una audiencia de desalojo este lunes por falta de pago y no sé qué hacer. El problema es que en el edificio no tenemos agua caliente desde hace casi tres semanas y los radiadores están completamente fríos. Hablé varias veces con el dueño pero no repara nada y la puerta de la caldera en el sótano siempre está con llave. Vivimos mi esposo, mi hija y yo, y entre los dos ganamos como dos mil doscientos dólares al mes limpiando oficinas.'\n\nTRANSLATED INTAKE (English): 'Hello good afternoon, I am calling because I have an eviction hearing this Monday for nonpayment and I do not know what to do. The problem is that in the building we have not had hot water for almost three weeks and the radiators are completely cold. I spoke several times with the landlord but he will not fix anything and the boiler room door in the cellar is always locked. My husband, my daughter, and I live here, and between the two of us we make about $2,200 a month ($26,400/yr) cleaning offices. We cannot pay if we are freezing.'",
        "created_at": "2026-12-08T09:00:00Z",
        "assigned_paralegal": "Elena Rostova",
        "has_agent_run": False,
        "agent_brief": None,
        "chat_history": []
    },
    {
        "case_id": "case-nyc-107-001",
        "case_number": "INT-2026-10701",
        "status": "ready_for_triage",
        "priority": "CRITICAL",
        "priority_rationale": "Eviction court hearing in 6 days (< 72h-1w threshold) combined with 4 open Class C immediately hazardous violations (no hot water, locked boiler room).",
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
        "intake_narrative": "Radiators are freezing cold, no hot water for 3 weeks, super padlocked the boiler room. Landlord served nonpayment petition. Court hearing on Monday, Dec 14.",
        "created_at": "2026-12-08T09:30:00Z",
        "assigned_paralegal": "Elena Rostova",
        "has_agent_run": False,
        "agent_brief": None,
        "chat_history": []
    },
    {
        "case_id": "case-nyc-107-002",
        "case_number": "INT-2026-10702",
        "status": "ready_for_triage",
        "priority": "HIGH",
        "priority_rationale": "Nonpayment notice of petition served; court hearing in 18 days. Severe active toxic black mold from untreated ceiling roof leak.",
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
        "intake_narrative": "Roof leak has penetrated ceiling drywall. Visible toxic black mold spreading in children's rear bedroom. Landlord ignored written notices.",
        "created_at": "2026-12-08T10:15:00Z",
        "assigned_paralegal": "Unassigned",
        "has_agent_run": False,
        "agent_brief": None,
        "chat_history": []
    },
    {
        "case_id": "case-nyc-107-003",
        "case_number": "INT-2026-10703",
        "status": "ready_for_triage",
        "priority": "CRITICAL",
        "priority_rationale": "Emergency nonpayment eviction hearing in 3 days! Peeling lead paint with 18-month-old child present in household.",
        "tenant_name": "Amara Diallo",
        "tenant_phone": "(917) 555-0814",
        "street_address": "2180 Grand Concourse",
        "unit_number": "Apt 5D",
        "block_address": "2100 block Grand Concourse",
        "borough": "Bronx",
        "census_tract": "36005022701",
        "court_date": "2026-12-11",
        "court_docket": "LT-309812-26/BX",
        "household_size": 4,
        "household_income": 28500,
        "monthly_rent": 1750,
        "rent_arrears": 3500,
        "allegations": ["LEAD_PAINT", "PEELING_PLASTER", "NONPAYMENT_EVICTION"],
        "intake_narrative": "Received 72-hour notice of eviction court date. Peeling lead-contaminated paint in living room where toddler plays. Landlord refuses abatement.",
        "created_at": "2026-12-08T11:00:00Z",
        "assigned_paralegal": "Unassigned",
        "has_agent_run": False,
        "agent_brief": None,
        "chat_history": []
    },
    {
        "case_id": "case-nyc-107-004",
        "case_number": "INT-2026-10704",
        "status": "in_progress",
        "priority": "HIGH",
        "priority_rationale": "Notice of petition served for Jan hearing. Cooking gas shut off building-wide for over 60 days.",
        "tenant_name": "Hector Alvarez",
        "tenant_phone": "(347) 555-0992",
        "street_address": "82-14 Roosevelt Ave",
        "unit_number": "Apt 3A",
        "block_address": "8200 block Roosevelt Avenue",
        "borough": "Queens",
        "census_tract": "36081026901",
        "court_date": "2026-12-28",
        "court_docket": "LT-304122-26/QN",
        "household_size": 2,
        "household_income": 34000,
        "monthly_rent": 1800,
        "rent_arrears": 1800,
        "allegations": ["NO_COOKING_GAS", "UNLAWFUL_SURCHARGE"],
        "intake_narrative": "Building-wide gas shut off since October. Landlord gave single hot plate and is illegally charging tenant $150 electric surcharge.",
        "created_at": "2026-12-08T11:45:00Z",
        "assigned_paralegal": "Elena Rostova",
        "has_agent_run": False,
        "agent_brief": None,
        "chat_history": []
    }
]


def ensure_address_validation(case):
    """Validates and caches the case address when coordinates are missing."""
    validation = case.get("address_validation") or {}
    if validation.get("latitude") is not None or not maps.is_configured():
        return validation
    result = maps.validate_address(case.get("street_address", ""), case.get("borough", ""))
    if "error" not in result:
        case["address_validation"] = result
        return result
    return validation


def streetview_location(case):
    """Locate the map from the 100-block only, never the tenant's house number."""
    block = re.sub(r"\s+block(\s+of)?\s+", " ", case.get("block_address", ""), flags=re.I)
    return {"address": f"{block}, {case.get('borough', '')}, NY"}


class NavigatorRequestHandler(SimpleHTTPRequestHandler):
    """Robust HTTP Request Handler serving static dashboard and REST API."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=os.path.join(repo_root, "static"), **kwargs)

    def _send_json(self, data, status=HTTPStatus.OK):
        body = json.dumps(data, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_streetview_meta(self, case):
        if not maps.is_configured():
            self._send_json({"available": False, "status": "NOT_CONFIGURED"})
            return
        meta = maps.streetview_metadata(**streetview_location(case))
        validation = case.get("address_validation") or {}
        self._send_json({
            "available": meta.get("status") == "OK",
            "status": meta.get("status"),
            "date": meta.get("date"),
            "formatted_address": case.get("block_address", ""),
            "verdict": validation.get("verdict"),
        })

    def _send_streetview_image(self, case):
        image = STREETVIEW_CACHE.get(case["case_id"])
        if image is None:
            image = maps.streetview_image(**streetview_location(case))
            if image:
                STREETVIEW_CACHE[case["case_id"]] = image
        if not image:
            self._send_json({"error": "Street View unavailable"}, status=HTTPStatus.NOT_FOUND)
            return
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(image)))
        self.send_header("Cache-Control", "private, max-age=86400")
        self.end_headers()
        self.wfile.write(image)

    def do_OPTIONS(self):
        self.send_response(HTTPStatus.NO_CONTENT)
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/cases":
            self._send_json({"cases": CASES, "total": len(CASES)})
            return

        if path == "/api/complaints":
            query = parse_qs(parsed.query)
            q = query.get("q", [""])[0].lower().strip()
            viol_class = query.get("class", [""])[0].strip()

            filtered = COMPLAINTS_NYC
            if viol_class and viol_class.lower() != "all":
                filtered = [c for c in filtered if c["violation_class"].lower() == viol_class.lower()]
            if q:
                filtered = [
                    c for c in filtered
                    if q in c["block_address"].lower()
                    or q in c["request_id"].lower()
                    or q in c["complaint_narrative"].lower()
                    or q in c["raw_complaint_type"].lower()
                ]
            self._send_json({
                "total": len(COMPLAINTS_NYC),
                "count": len(filtered),
                "complaints": filtered,
                "breakdown": {
                    "class_c": sum(1 for c in COMPLAINTS_NYC if c["violation_class"] == "Class C"),
                    "class_b": sum(1 for c in COMPLAINTS_NYC if c["violation_class"] == "Class B"),
                    "class_a": sum(1 for c in COMPLAINTS_NYC if c["violation_class"] == "Class A"),
                }
            })
            return

        if path == "/api/audit":
            self._send_json(AUDIT_SUMMARY)
            return

        if path == "/api/scenarios":
            scenarios_file = os.path.join(repo_root, "ui_data_package", "multilingual_intake_scenarios.json")
            if os.path.exists(scenarios_file):
                with open(scenarios_file, "r", encoding="utf-8") as f:
                    self._send_json(json.load(f))
            else:
                self._send_json([])
            return

        sv_match = re.match(r"^/api/cases/([^/]+)/streetview(?:/meta|\.jpg)$", path)
        if sv_match:
            case = next((c for c in CASES if c["case_id"] == sv_match.group(1)), None)
            if not case:
                self._send_json({"error": "Case not found"}, status=HTTPStatus.NOT_FOUND)
                return
            if path.endswith("/meta"):
                self._send_streetview_meta(case)
            else:
                self._send_streetview_image(case)
            return

        if path.startswith("/api/cases/"):
            case_id = path.replace("/api/cases/", "").strip("/")
            case = next((c for c in CASES if c["case_id"] == case_id), None)
            if case:
                self._send_json(case)
            else:
                self._send_json({"error": "Case not found"}, status=HTTPStatus.NOT_FOUND)
            return

        # Serve static assets
        if path == "/" or not path or path == "/index.html":
            self.path = "/index.html"
        super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        content_len = int(self.headers.get("Content-Length", 0))
        raw_body = self.rfile.read(content_len).decode("utf-8") if content_len > 0 else "{}"
        try:
            payload = json.loads(raw_body)
        except Exception:
            payload = {}

        # POST /api/validate-address - Google Address Validation for intake
        if path == "/api/validate-address":
            result = maps.validate_address(
                payload.get("street_address", ""), payload.get("borough", "")
            )
            self._send_json(result)
            return

        # POST /api/cases - Add new walk-in intake
        if path == "/api/cases":
            new_id = f"case-nyc-107-{len(CASES)+1:03d}"
            case_num = f"INT-2026-107{len(CASES)+1:02d}"

            street = payload.get("street_address", "").strip()
            unit = payload.get("unit_number", "").strip()
            block = coarsen_address(street, unit)

            # Default hearing date: 7 days from today if not specified
            court_date_str = payload.get("court_date", "").strip()
            if not court_date_str:
                court_date_str = (date.today() + timedelta(days=7)).isoformat()

            days_to_hearing = 999
            try:
                c_date = datetime.strptime(court_date_str, "%Y-%m-%d").date()
                days_to_hearing = (c_date - date.today()).days
            except Exception:
                pass

            # Default priority: respect user priority if provided, else compute by urgency
            user_priority = payload.get("priority", "").strip().upper()
            if user_priority in ["CRITICAL", "HIGH", "ELEVATED", "NORMAL"]:
                priority = user_priority
                rationale = f"Triage assigned {user_priority} priority (hearing in {days_to_hearing} days)."
            elif days_to_hearing <= 7:
                priority = "CRITICAL"
                rationale = f"Eviction hearing in {days_to_hearing} days (< 7 days threshold)."
            elif days_to_hearing <= 21:
                priority = "HIGH"
                rationale = f"Eviction hearing in {days_to_hearing} days (< 21 days threshold)."
            else:
                priority = "NORMAL"
                rationale = "Standard clinic review timeline."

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
                "allegations": payload.get("allegations", ["HABITABILITY_DEFECT"]),
                "intake_narrative": payload.get("intake_narrative", ""),
                "created_at": datetime.utcnow().isoformat() + "Z",
                "assigned_paralegal": "Unassigned",
                "has_agent_run": False,
                "agent_brief": None,
                "chat_history": [],
                "address_validation": payload.get("address_validation"),
            }
            ensure_address_validation(new_case)
            CASES.insert(0, new_case)
            self._send_json(new_case, status=HTTPStatus.CREATED)
            return

        # POST /api/cases/<id>/accept - Assign case to paralegal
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

        # POST /api/cases/<id>/research - Run agent pipeline & generate brief
        if re.match(r"^/api/cases/[^/]+/research$", path):
            case_id = path.split("/")[3]
            case = next((c for c in CASES if c["case_id"] == case_id), None)
            if not case:
                self._send_json({"error": "Case not found"}, status=HTTPStatus.NOT_FOUND)
                return

            # Real tools and agent: see live.py
            if live:
                brief, greeting = live.research(case)
            else:
                first_allegation = (case.get("allegations", ["habitability"])[0].lower().replace("no_", "").replace("_", " "))
                offline_311 = None
                if draft_311_inspection_request:
                    offline_311 = draft_311_inspection_request(
                        block_address=case.get("block_address", "NYC block"),
                        hazard_category=first_allegation,
                        narrative_details=case.get("intake_narrative", ""),
                        affected_rooms="living areas / apartment"
                    )
                brief, greeting = {
                    "status": "ok",
                    "draft_311": offline_311,
                    "corroborating_records": [],
                    "excluded_records": [],
                    "statutes": [],
                    "relief_programs": [],
                    "neighborhood_risk": {},
                    "evidentiary_caveat": "Local offline mode: Configure GCP Application Default Credentials to run live BigQuery agent."
                }, "Agent running in offline mode. Please configure GCP ADC."
            case["has_agent_run"] = True
            case["agent_brief"] = brief
            case["chat_history"] = [{"role": "assistant", "text": greeting}]
            self._send_json(case)
            return

        # POST /api/cases/<id>/draft-311 - Draft formal 311 housing inspection request
        if re.match(r"^/api/cases/[^/]+/draft-311$", path):
            case_id = path.split("/")[3]
            case = next((c for c in CASES if c["case_id"] == case_id), None)
            if not case:
                self._send_json({"error": "Case not found"}, status=HTTPStatus.NOT_FOUND)
                return

            hazard_cat = payload.get("hazard_category") or (
                case.get("allegations", ["habitability"])[0].lower().replace("no_", "").replace("_", " ")
            )
            narrative = payload.get("narrative_details") or case.get("intake_narrative", "")
            affected_rooms = payload.get("affected_rooms", "Living areas / apartment")
            indoor_temp = payload.get("indoor_temp_f")
            landlord_date = payload.get("landlord_notified_date")

            if draft_311_inspection_request:
                try:
                    temp_val = int(indoor_temp) if indoor_temp is not None and str(indoor_temp).strip().lstrip("-").isdigit() else None
                except Exception:
                    temp_val = None
                draft_res = draft_311_inspection_request(
                    block_address=case.get("block_address", "NYC block"),
                    hazard_category=hazard_cat,
                    narrative_details=narrative,
                    affected_rooms=affected_rooms,
                    indoor_temp_f=temp_val,
                    landlord_notified_date=landlord_date
                )
            else:
                draft_res = {
                    "status": "ok",
                    "request_draft": f"DRAFT 311 HOUSING INSPECTION REQUEST\nLocation: {case.get('block_address', 'NYC')}\nCondition: {hazard_cat}\nRooms: {affected_rooms}\nTenant reports: {narrative}",
                    "tenant_evidence_checklist": [
                        "Date- and time-stamped photos or video of condition",
                        "Copies or screenshots of repair requests sent to landlord",
                        "Lease or court papers showing tenant unit"
                    ],
                    "city_caveat": "The city (HPD) decides inspection timing and whether any violation applies."
                }

            case["draft_311"] = draft_res
            if case.get("agent_brief") and isinstance(case["agent_brief"], dict):
                case["agent_brief"]["draft_311"] = draft_res
            self._send_json(draft_res)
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

            if live:
                ai_reply = live.chat(case, user_msg)
            else:
                ai_reply = "Live agent bridge offline. Please configure GCP Application Default Credentials."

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


def run_server(port=8770):
    server_address = (os.environ.get("HOST", "127.0.0.1"), port)
    httpd = ThreadingHTTPServer(server_address, NavigatorRequestHandler)
    print(f"🚀 Paralegal Navigator Console running at http://localhost:{port}")
    httpd.serve_forever()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8770))
    run_server(port)
