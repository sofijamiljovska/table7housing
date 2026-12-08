"""Statute, relief program and neighborhood tools. Rules and math live here."""

import os
from datetime import date

import google.auth
from google.cloud import bigquery

from .search import DATASET, EVIDENCE_CHECKLIST, _block_key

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


def check_parcel_tax_distress(block_address: str, bbl: str | None = None) -> dict:
    """Check whether properties on this 100-block or parcel have active tax liens or utility debt.

    Args:
        block_address: The 100-block address, e.g. '1300 block of St. Nicholas Avenue, New York'.
        bbl: Optional 10-digit Borough-Block-Lot parcel identifier.

    Returns:
        status "ok", summary of tax liens, utility water arrears, and legal caveats.
    """
    key = _block_key(block_address)
    rows = []

    # 1. Try BigQuery if table exists
    try:
        query = f"""
            SELECT bbl, block_address, building_class, has_active_tax_lien,
                   tax_lien_year, lien_amount_bracket, utility_water_debt_pending, landlord_entity_type
            FROM `{DATASET}.parcel_tax_liens`
            WHERE block_key = @block_key OR (@bbl IS NOT NULL AND bbl = @bbl)
            LIMIT 20
        """
        _, project = google.auth.default()
        client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT", project), location="US")
        config = bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ScalarQueryParameter("block_key", "STRING", key),
                bigquery.ScalarQueryParameter("bbl", "STRING", bbl),
            ]
        )
        rows = [dict(r) for r in client.query(query, job_config=config).result(timeout=3)]
    except Exception:  # noqa: BLE001
        rows = []

    # 2. Fallback to local Parquet snapshot if BigQuery is unavailable or returned empty
    if not rows:
        parquet_path = os.path.join(os.path.dirname(__file__), "..", "data", "parcel_tax_liens.parquet")
        if os.path.exists(parquet_path):
            import pandas as pd
            df = pd.read_parquet(parquet_path)
            mask = df["block_key"] == key
            if bbl:
                mask = mask | (df["bbl"] == bbl)
            filtered = df[mask]
            rows = filtered.to_dict(orient="records")
            df = pd.read_parquet(parquet_path)
            mask = df["block_key"] == key
            if bbl:
                mask = mask | (df["bbl"] == bbl)
            filtered = df[mask]
            rows = filtered.to_dict(orient="records")

    if not rows:
        return {
            "status": "ok",
            "matches_found": False,
            "message": f"No municipal tax lien or utility shutoff records found for {block_address}.",
            "caution": "Absence of records in the DOF tax lien sale list does not confirm financial health.",
        }

    liens = [r for r in rows if r.get("has_active_tax_lien")]
    utility_debts = [r for r in rows if r.get("utility_water_debt_pending")]

    return {
        "status": "ok",
        "matches_found": True,
        "block_address": block_address,
        "total_parcels_evaluated": len(rows),
        "parcels_with_active_tax_liens": len(liens),
        "parcels_with_utility_water_debt": len(utility_debts),
        "records": rows,
        "what_it_proves": (
            "Corroborates municipal property tax debt and/or DEP water arrears on parcels along this block. "
            "Municipal arrears frequently indicate landlord financial distress and deferred building maintenance."
        ),
        "what_it_cannot_prove": (
            "Does not prove immediate foreclosure, transfer of deed, or that water service is currently shut off at "
            "a specific tenant's meter. Requires an attorney to verify on ACRIS before raising in court."
        ),
    }

