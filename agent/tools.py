"""Statute, relief program and neighborhood tools. Rules and math live here."""

import os
from datetime import date

import google.auth
from google.cloud import bigquery

from .search import DATASET, _block_key

METRO = "New York"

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
        guidelines = _query(
            f"SELECT household_size, fpl_100pct_annual, year, source_url "
            f"FROM `{DATASET}.fpl_poverty_guidelines`"
        )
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
        "EMERGENCY TIER (<=72h): Hearing is imminent. Prioritize filing an emergency Order to Show Cause (OSC) "
        "for a Stay of Eviction to halt warrant execution, paired with fast-disbursing emergency cash assistance (e.g. One-Shot Deal). "
        "Standard multi-week vouchers cannot disburse in time."
        if days_left <= 3
        else "STANDARD DEFENSE TIER (>=20d): Sufficient preparation window. Prioritize substantive statutory habitability defenses "
        "(Warranty of Habitability rent abatement calculation, rent escrow deposit, repair-and-deduct) and complete ongoing subsidy applications."
        if days_left >= 20
        else "NEAR-TERM TIER: Pursue expedited emergency arrears grant while preparing statutory habitability answer."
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

    return {
        "status": "ok",
        "days_until_hearing": days_left,
        "urgency_tier": urgency_tier,
        "deadline_defense_strategy": defense_strategy,
        "income_screen": income,
        "programs": programs,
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
    affected_rooms: str = "entire apartment",
    indoor_temp_f: int | None = None,
    landlord_notified_date: str | None = None,
) -> dict:
    """Structure a new habitability complaint into an official municipal 311 inspection request.

    Use when a tenant reports an active defect that has not yet been reported to 311,
    or when search_complaints returns no open records on the tenant's block.

    Args:
        block_address: 100-block and street, e.g. "1300 block St Nicholas Avenue".
        hazard_category: Primary hazard: "heat", "hot_water", "mold", "lead_paint",
            "electrical", "plumbing_leak", or "structural".
        narrative_details: Plain-English factual description of the issue.
        affected_rooms: Specific rooms impacted, e.g. "living room and bedroom".
        indoor_temp_f: Indoor ambient thermometer reading in degrees Fahrenheit if heat-related.
        landlord_notified_date: Date or timeframe landlord/super was notified in writing.

    Returns:
        status "ok", municipal violation classification, statutory legal mandate,
        official 311 submission text, tenant evidence gathering checklist, and
        zero-record relief routing advice.
    """
    cat = hazard_category.strip().lower().replace(" ", "_")

    if cat in ("heat", "heating", "no_heat"):
        violation_class = "Class C - Immediately Hazardous (NYC Admin Code § 27-2029)"
        statutory_mandate = (
            "Under NYC Admin Code § 27-2029, during heat season (October 1 - May 31), building owners must maintain indoor "
            "temperatures of at least 68°F between 6:00 AM and 10:00 PM if outdoor temperatures "
            "fall below 55°F, and at least 62°F inside between 10:00 PM and 6:00 AM regardless of outdoor temperature."
        )
        is_emergency = indoor_temp_f is not None and indoor_temp_f < 68
    elif cat in ("hot_water", "no_hot_water"):
        violation_class = "Class C - Immediately Hazardous (NYC Admin Code § 27-2031)"
        statutory_mandate = (
            "Under NYC Admin Code § 27-2031, building owners must provide hot water 365 days per year at a constant minimum temperature "
            "of 120°F at all taps."
        )
        is_emergency = True
    elif cat in ("lead", "lead_paint"):
        violation_class = "Class C - Immediately Hazardous (NYC Admin Code § 27-2056.3 / Local Law 1)"
        statutory_mandate = (
            "Under NYC Admin Code § 27-2056.3 (Local Law 1), peeling paint in pre-1960 multi-family dwellings where a child under 6 resides is presumed "
            "to be lead paint and constitutes an immediately hazardous Class C violation requiring prompt abatement."
        )
        is_emergency = True
    elif cat in ("electrical", "fire_hazard", "water_intrusion_electrical"):
        violation_class = "Class C - Immediately Hazardous (NYC Admin Code § 27-2033)"
        statutory_mandate = (
            "Under NYC Admin Code § 27-2033, exposed electrical wiring, sparks, or water infiltration into breaker boxes and fixtures "
            "present imminent life-safety hazards requiring emergency code enforcement dispatch."
        )
        is_emergency = True
    elif cat in ("mold", "dampness"):
        violation_class = "Class B - Hazardous (NYC Admin Code § 27-2017.4 / Local Law 55)"
        statutory_mandate = (
            "Under NYC Admin Code § 27-2017.4 (Local Law 55), building owners must keep residential buildings free of indoor mold hazards and underlying "
            "water leaks. Mold conditions covering 10+ square feet trigger mandatory certified remediation."
        )
        is_emergency = False
    elif cat in ("plumbing", "plumbing_leak", "sewage"):
        violation_class = "Class C - Immediately Hazardous" if "sewage" in narrative_details.lower() else "Class B - Hazardous"
        statutory_mandate = (
            "All plumbing fixtures and drainage systems must be maintained in good working condition without "
            "active leaks or back-ups under NYC Admin Code § 27-2026."
        )
        is_emergency = "sewage" in narrative_details.lower()
    else:
        violation_class = "Class B - Hazardous (NYC Housing Maintenance Code)"
        statutory_mandate = (
            "The owner must keep the premises in good repair and comply with all applicable habitability standards."
        )
        is_emergency = False

    submission_lines = [
        f"MUNICIPAL HOUSING INSPECTOR DISPATCH REQUEST [{violation_class.upper()}]",
        f"Target Location: {block_address}",
        f"Hazard Category: {hazard_category.title()} | Affected Area: {affected_rooms}",
        f"Condition Description: {narrative_details}",
    ]
    if indoor_temp_f is not None:
        submission_lines.append(
            f"Observed Indoor Temperature: {indoor_temp_f}°F (Legally deficient under NYC Heat Mandate)"
        )
    if landlord_notified_date:
        submission_lines.append(
            f"Prior Notice to Landlord: Yes (Notified on or around {landlord_notified_date})"
        )
    else:
        submission_lines.append("Prior Notice to Landlord: Tenant reported to landlord/super; condition uncorrected.")
    submission_lines.append(
        "Request: Immediate physical inspection by Department of Housing Preservation & Development (HPD)."
    )

    checklist = [
        "Photographic & Video Evidence: Take timestamped, wide-angle and close-up photos/videos of the defective condition.",
        "Written Notice Archive: Preserve copies, screenshots, or delivery receipts of all text messages, emails, or certified letters sent to landlord/super.",
        "Out-of-Pocket Receipts: Retain receipts for any mitigation expenses (space heaters, bottled water, repair supplies).",
    ]
    if "heat" in cat or "hot_water" in cat:
        checklist.insert(
            0,
            "Daily Room Temperature Log: Record indoor temperature 3 times daily (morning ~7am, midday ~2pm, evening ~9pm) with a photo of the thermometer alongside a visible date/clock.",
        )

    return {
        "status": "ok",
        "block_address": block_address,
        "hazard_category": hazard_category,
        "violation_classification": violation_class,
        "is_emergency_priority": is_emergency,
        "statutory_mandate": statutory_mandate,
        "official_311_submission_script": "\n".join(submission_lines),
        "tenant_evidence_checklist": checklist,
        "zero_record_relief_guidance": (
            "While municipal inspection is pending, immediately screen tenant for emergency programs that "
            "do NOT require an open city habitability record (requires_open_habitability_case = False), "
            "such as HRA One-Shot Deal or HEAP Emergency Cash Assistance."
        ),
    }

