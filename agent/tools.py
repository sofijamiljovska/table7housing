"""Statute, relief program and neighborhood tools. Rules and math live here."""

import os
from datetime import date

import google.auth
from google.cloud import bigquery

from .search import DATASET, EVIDENCE_CHECKLIST, _block_key

METRO = "New York"

_FALLBACK_FPL_GUIDELINES = [
    {"household_size": 1, "fpl_100pct_annual": 15960, "year": 2026, "source_url": "https://aspe.hhs.gov/poverty-guidelines"},
    {"household_size": 2, "fpl_100pct_annual": 21640, "year": 2026, "source_url": "https://aspe.hhs.gov/poverty-guidelines"},
    {"household_size": 3, "fpl_100pct_annual": 27320, "year": 2026, "source_url": "https://aspe.hhs.gov/poverty-guidelines"},
    {"household_size": 4, "fpl_100pct_annual": 33000, "year": 2026, "source_url": "https://aspe.hhs.gov/poverty-guidelines"},
    {"household_size": 5, "fpl_100pct_annual": 38680, "year": 2026, "source_url": "https://aspe.hhs.gov/poverty-guidelines"},
    {"household_size": 6, "fpl_100pct_annual": 44360, "year": 2026, "source_url": "https://aspe.hhs.gov/poverty-guidelines"},
    {"household_size": 7, "fpl_100pct_annual": 50040, "year": 2026, "source_url": "https://aspe.hhs.gov/poverty-guidelines"},
    {"household_size": 8, "fpl_100pct_annual": 55720, "year": 2026, "source_url": "https://aspe.hhs.gov/poverty-guidelines"},
]

# Caveats the dataset summaries leave out. Remove one only after an official source
# has been checked (see docs/eligibility.md).
_STATUTE_CAUTIONS = {
    "STAT-NY-03": (
        "DO NOT present as an available defense without attorney review. MDL 302-a is "
        "understood to apply only to listed rent-impairing violations left uncorrected "
        "for about six months, with rent deposited in court; SSL 143-b is aimed at "
        "tenants receiving public assistance. Not yet verified."
    ),
}

def _hearing_plan(days_left: int) -> dict:
    """Deterministic priority order based on days until the hearing."""
    if days_left <= 3:
        return {
            "priority": "court_day_first",
            "cutoff_rule": "3 days or fewer until hearing",
            "steps": [
                "Prepare court-day packet first with cited 100-block record IDs and tenant evidence",
                "Flag a possible adjournment request for the supervising attorney to consider",
                "Screen emergency relief programs that do not require an open habitability case",
            ],
        }
    return {
        "priority": "inspection_first",
        "cutoff_rule": "More than 3 days until hearing",
        "steps": [
            "Submit a 311 inspection request first for any hazard not yet in the public record",
            "Gather tenant-side evidence before the hearing date",
            "Screen matching relief programs and confirm open-case and income requirements",
        ],
    }


def _query(sql: str) -> list[dict]:
    _, project = google.auth.default()
    client = bigquery.Client(
        project=os.getenv("GOOGLE_CLOUD_PROJECT", project), location="US"
    )
    config = bigquery.QueryJobConfig(
        query_parameters=[bigquery.ScalarQueryParameter("metro", "STRING", METRO)],
        maximum_bytes_billed=10**9,
    )
    return [dict(r) for r in client.query(sql, job_config=config).result(timeout=60)]


def _failed(exc: Exception) -> dict:
    return {"status": "error", "error_type": "query_failed", "message": str(exc)[:300]}


def get_statutes() -> dict:
    """Get the New York housing statute summaries that may support a tenant.

    Returns:
        status "ok" and statutes with code_citation, ordinance_title, summary and,
        where relevant, a caution that must be repeated to the user.
    """
    try:
        rows = _query(
            f"SELECT statute_section_id, jurisdiction, code_citation, ordinance_title, "
            f"raw_statute_text AS summary FROM `{DATASET}.municipal_housing_ordinance_statutes` "
            f"WHERE metro_area = @metro ORDER BY statute_section_id"
        )
    except Exception as exc:  # noqa: BLE001
        return _failed(exc)
    for row in rows:
        if caution := _STATUTE_CAUTIONS.get(row["statute_section_id"]):
            row["caution"] = caution
    return {
        "status": "ok",
        "statutes": rows,
        "note": "These are dataset summaries, not the statutory text. Verify before filing.",
    }


def income_check(annual_income_usd: int, guideline: dict | None) -> dict:
    """Compare income with 200% of the poverty guideline row for this household size."""
    if guideline is None:
        return {"result": "not_checked",
                "reason": "No poverty guideline figure for this household size."}
    cap = guideline["fpl_100pct_annual"] * 2
    return {"result": "within_cap" if annual_income_usd <= cap else "over_cap",
            "cap_usd": cap, "guideline_year": guideline["year"],
            "source_url": guideline["source_url"]}


def check_relief_programs(
    household_size: int,
    annual_income_usd: int,
    hearing_date: str,
    open_violations_on_block: bool,
) -> dict:
    """Screen the household against New York relief programs. Never decides eligibility.

    Args:
        household_size: Number of people in the household.
        annual_income_usd: Yearly household income in whole dollars.
        hearing_date: Court date as YYYY-MM-DD.
        open_violations_on_block: True only if search_complaints returned matches.

    Returns:
        status "ok", days_until_hearing, the income screen and each program with
        what still has to be confirmed.
    """
    if household_size < 1 or annual_income_usd < 0:
        return {"status": "error", "error_type": "invalid_input",
                "message": "Household size must be 1 or more and income 0 or more."}
    try:
        days_left = (date.fromisoformat(hearing_date) - date.today()).days
    except ValueError:
        return {"status": "error", "error_type": "invalid_input",
                "message": "hearing_date must be YYYY-MM-DD."}
    try:
        programs = _query(
            f"SELECT program_name, administering_agency, service_region, "
            f"requires_open_habitability_case, raw_bulletin_text AS summary, intake_url "
            f"FROM `{DATASET}.rental_relief_program_bulletins` WHERE metro_area = @metro "
            f"ORDER BY bulletin_id"
        )
        try:
            guidelines = _query(
                f"SELECT household_size, fpl_100pct_annual, year, source_url "
                f"FROM `{DATASET}.fpl_poverty_guidelines`"
            )
        except Exception:  # Fallback to official HHS FPL guidelines if table is not yet staged in BigQuery
            guidelines = _FALLBACK_FPL_GUIDELINES
    except Exception as exc:  # noqa: BLE001
        return _failed(exc)

    guideline = next((g for g in guidelines if g["household_size"] == household_size), None)
    income = income_check(annual_income_usd, guideline)

    urgency_tier = (
        "EMERGENCY_72_HOURS" if days_left <= 3
        else "STANDARD_DEFENSE_30_DAYS" if days_left >= 20
        else "NEAR_TERM"
    )

    defense_strategy = (
        "EMERGENCY TIER (<=3 days): Hearing is imminent. Put court-day preparation first; "
        "flag a possible adjournment or stay request for the attorney to consider, paired with "
        "fast-disbursing emergency cash assistance (e.g. One-Shot Deal)."
        if days_left <= 3
        else "STANDARD DEFENSE TIER (>=20 days): Sufficient preparation window. Put 311 inspection "
        "requests and evidence collection first, and flag habitability defenses for the attorney "
        "to assess alongside ongoing subsidy applications."
        if days_left >= 20
        else "NEAR-TERM TIER (>3 days): Put 311 inspection requests for uncorroborated hazards first "
        "while screening expedited emergency arrears grants and preparing the intake packet for attorney review."
    )

    for program in programs:
        to_confirm = ["Program is still accepting applications and funds remain"]
        # Apply the cap only to programs whose own description states it.
        has_income_cap = "200%" in program["summary"]
        if not has_income_cap:
            to_confirm.append("Income rules: none stated in our data")
        elif income["result"] == "not_checked":
            to_confirm.append("Income is at or below 200% of the Federal Poverty Level")
        if program["requires_open_habitability_case"]:
            to_confirm.append(
                "An open violation exists at the tenant's own building"
                if open_violations_on_block
                else "No open block record found; an inspection request is likely needed"
            )
        if program["service_region"] == "Bronx & Brooklyn":
            to_confirm.append("The tenant lives in the Bronx or Brooklyn")
        over = has_income_cap and income["result"] == "over_cap"
        program["screen"] = "over_income_cap" if over else "possible"
        program["to_confirm"] = to_confirm

        # Deadline awareness weighting
        p_name = program["program_name"].lower()
        if days_left <= 3:
            if "emergency" in p_name or "one shot" in p_name:
                program["urgency_priority"] = "HIGH_PRIORITY (Emergency cash grant for imminent hearing)"
            else:
                program["urgency_priority"] = "LOW_PRIORITY (Processing timeline likely exceeds 72 hours; seek stay first)"
        elif days_left >= 20:
            if "prevention" in p_name or "subsidy" in p_name or "fheps" in p_name:
                program["urgency_priority"] = "HIGH_PRIORITY (Ideal 30-day window for ongoing subsidy enrollment)"
            else:
                program["urgency_priority"] = "STANDARD_PRIORITY"
        else:
            program["urgency_priority"] = "STANDARD_PRIORITY"

    no_open_case_programs = [
        p["program_name"] for p in programs if not p["requires_open_habitability_case"]
    ]
    uncorroborated_fallback = {
        "applies_when": (
            "Any reported hazard has no matching open 100-block record "
            "(for example, no heat when records only show hot water, or zero open records on the block)."
        ),
        "evidence_checklist": EVIDENCE_CHECKLIST,
        "nyc_311_report_template": (
            "Residential tenant reporting: <uncorroborated condition>. "
            "Requesting an HPD housing inspection for the apartment."
        ),
        "city_caveat": (
            "The city (HPD) decides inspection timing and whether any violation or class applies; "
            "filing a 311 report does not guarantee a specific violation class."
        ),
        "programs_without_open_case_requirement": no_open_case_programs,
        "attorney_note": (
            "Any request to adjourn the hearing or raise a statutory defense is for the "
            "supervising attorney to consider, not legal advice."
        ),
    }

    return {
        "status": "ok",
        "days_until_hearing": days_left,
        "hearing_plan": _hearing_plan(days_left),
        "urgency_tier": urgency_tier,
        "deadline_defense_strategy": defense_strategy,
        "income_screen": income,
        "programs": programs,
        "uncorroborated_hazard_fallback": uncorroborated_fallback,
    }


def get_neighborhood_context(block_address: str) -> dict:
    """Get rent burden and eviction pressure for the block's census tract.

    Args:
        block_address: 100-block and street, e.g. "1300 block St Nicholas Avenue".

    Returns:
        status "ok" with tract figures beside city figures, or "block_not_found".
        Eviction filings are modeled estimates, not court records.
    """
    try:
        blocks = _query(
            f"SELECT DISTINCT block_address, census_tract_geoid "
            f"FROM `{DATASET}.municipal_311_housing_complaints` WHERE metro_area = @metro"
        )
        key = _block_key(block_address)
        tracts = sorted({b["census_tract_geoid"] for b in blocks
                         if _block_key(b["block_address"]) == key})
        if not tracts:
            return {"status": "block_not_found"}
        # Filings have four quarters per tract: aggregate before joining.
        rows = _query(f"""
            WITH filings AS (
              SELECT census_tract_geoid,
                     SUM(nonpayment_filings_count + holdover_or_no_fault_filings_count) AS annual
              FROM `{DATASET}.court_eviction_filings` GROUP BY census_tract_geoid
            )
            SELECT a.census_tract_geoid,
                   ROUND(100 * SAFE_DIVIDE(a.renter_hh_rent_50_pct_plus_count,
                                           a.renter_occupied_units), 1) AS severe_burden_pct,
                   f.annual AS modeled_annual_filings,
                   ROUND(100 * SUM(a.renter_hh_rent_50_pct_plus_count) OVER ()
                         / SUM(a.renter_occupied_units) OVER (), 1) AS city_severe_burden_pct,
                   ROUND(AVG(f.annual) OVER (), 0) AS city_avg_modeled_filings_per_tract
            FROM `{DATASET}.acs_tract_housing_tenure` AS a
            LEFT JOIN filings AS f USING (census_tract_geoid)
            WHERE a.metro_area = @metro
        """)
    except Exception as exc:  # noqa: BLE001
        return _failed(exc)
    return {
        "status": "ok",
        "tract": next(r for r in rows if r["census_tract_geoid"] == tracts[0]),
        "provenance": "Rent burden: US Census ACS (real). Eviction filings: modeled. "
                      "'City' means the tracts in this dataset.",
    }


def draft_311_inspection_request(
    block_address: str,
    hazard_category: str,
    narrative_details: str,
    affected_rooms: str = "not specified",
    indoor_temp_f: int | None = None,
    landlord_notified_date: str | None = None,
) -> dict:
    """Draft a 311 inspection request for a condition with no matching open record.

    The city decides whether there is a violation and its class. This only drafts text.

    Args:
        block_address: 100-block and street, e.g. "1300 block St Nicholas Avenue".
        hazard_category: e.g. "heat", "hot_water", "mold", "electrical", "plumbing_leak".
        narrative_details: Plain-English facts the tenant reports.
        affected_rooms: Rooms affected, if the tenant said.
        indoor_temp_f: Indoor temperature in Fahrenheit, only if actually measured.
        landlord_notified_date: When the landlord was told, only if the tenant said.

    Returns:
        status "ok", the draft request text, an evidence checklist and a caveat.
    """
    if not block_address.strip() or not narrative_details.strip():
        return {"status": "error", "error_type": "invalid_input",
                "message": "A block and a description of the condition are required."}
    category = hazard_category.strip().lower().replace(" ", "_")
    lines = [
        "DRAFT 311 HOUSING INSPECTION REQUEST",
        f"Location: {block_address}",
        f"Condition type: {category.replace('_', ' ')}",
        f"Rooms affected: {affected_rooms}",
        f"Tenant reports: {narrative_details}",
    ]
    if indoor_temp_f is not None:
        lines.append(f"Indoor temperature measured: {indoor_temp_f} F")
    lines.append(
        f"Landlord notified: {landlord_notified_date}" if landlord_notified_date
        else "Landlord notified: not yet confirmed")
    lines.append("Request: a housing inspection by HPD.")

    checklist = list(EVIDENCE_CHECKLIST)
    if "heat" in category or "hot_water" in category:
        checklist.append("Dated log of indoor or water temperature readings, with photos")

    return {
        "status": "ok",
        "request_draft": "\n".join(lines),
        "tenant_evidence_checklist": checklist,
        "city_caveat": (
            "The city (HPD) decides inspection timing and whether any violation or class "
            "applies. Do not tell the tenant what class to expect."
        ),
        "relief_note": "Screen relief programs that do not require an open habitability case.",
    }
