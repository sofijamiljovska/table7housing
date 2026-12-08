"""Semantic search over 311 narratives, with eligibility rules applied in code."""

import os
import re

import google.auth
from google.cloud import bigquery

DATASET = os.getenv("A4I_DATASET", "a4i_housing")

# top_k => -1 ranks every row, so eligibility filtering can never starve the results.
_SEARCH_SQL = f"""
SELECT
  base.request_id, base.block_address, base.census_tract_geoid,
  base.property_type, base.raw_complaint_type, base.inspection_status,
  base.created_date, base.closed_date, base.complaint_narrative,
  base.data_provenance,
  ROUND(1 - distance, 4) AS similarity
FROM VECTOR_SEARCH(
  TABLE `{DATASET}.complaints_embedded`,
  'embedding',
  (SELECT AI.EMBED(@problem, connection_id => 'us.a4i-vertex',
                   endpoint => 'gemini-embedding-2').result AS query_vec),
  query_column_to_search => 'query_vec',
  top_k => -1,
  distance_type => 'COSINE',
  options => '{{"use_brute_force":true}}'
)
ORDER BY similarity DESC
"""

_SYNONYMS = {"avenue": "ave", "street": "st", "saint": "st", "boulevard": "blvd",
             "road": "rd", "place": "pl", "drive": "dr"}


def _block_key(address: str) -> str:
    """'1300 block of St. Nicholas Avenue, New York' -> '1300 block st nicholas ave'."""
    words = re.sub(r"[^a-z0-9 ]", " ", address.split(",")[0].lower()).split()
    return " ".join(_SYNONYMS.get(w, w) for w in words if w != "of")


def _exclusion_reason(row: dict) -> str | None:
    if row["property_type"] != "Residential":
        return f"Not residential ({row['property_type']} property)"
    if row["closed_date"] is not None:
        return f"{row['inspection_status']} on {row['closed_date']}"
    return None


def _public(row: dict) -> dict:
    out = {k: (str(v) if k.endswith("_date") and v else v) for k, v in row.items()}
    out["planted_test_case"] = row["request_id"].startswith("DECOY-")
    return out


def classify(rows: list[dict], block_address: str, limit: int) -> dict:
    """Split ranked rows into block evidence, nearby evidence and exclusions."""
    key = _block_key(block_address)
    on_block = [r for r in rows if _block_key(r["block_address"]) == key]
    tracts = {r["census_tract_geoid"] for r in on_block}

    matches = [_public(r) for r in on_block if not _exclusion_reason(r)]
    nearby = [
        _public(r) for r in rows
        if r["census_tract_geoid"] in tracts
        and _block_key(r["block_address"]) != key
        and not _exclusion_reason(r)
    ]
    excluded = [
        {**_public(r), "excluded_because": _exclusion_reason(r),
         "on_this_block": _block_key(r["block_address"]) == key}
        for r in rows if _exclusion_reason(r)
    ]
    fallback = None
    if not matches:
        fallback = {
            "under_reporting_warning": (
                "ZERO OPEN CITY RECORDS ON BLOCK: In high-burden areas (e.g. Baton Rouge where 94% of "
                "complaints are closed) or uninspected blocks, 311 under-reporting is common due to "
                "tenant fear of retaliation or municipal backlogs. Absence of 311 records does NOT disprove defects."
            ),
            "affirmative_inspection_draft": (
                f"Draft formal municipal inspection request for {block_address}: Request immediate city inspector "
                "dispatch for emergency habitability conditions under municipal housing code."
            ),
            "tenant_evidence_checklist": [
                "Dated timestamped photographs and video walkthrough with visible timestamp or news anchor",
                "Daily room temperature log recorded 3x daily in primary living area",
                "Copies of all written notices/texts sent to landlord or property manager",
                "Receipts for emergency space heaters, portable hot water, or independent repair estimates",
            ],
            "relief_routing": "Route immediately to relief programs where requires_open_habitability_case = False while inspection is pending.",
        }
    return {
        "status": "ok" if matches else "no_open_records_on_block",
        "block_searched": block_address,
        "matches": matches[:limit],
        "same_census_tract": nearby[:limit],
        "excluded_citywide": excluded[:limit],
        "under_reporting_fallback": fallback,
        "evidence_limit": (
            "A 100-block record does not show which building or unit is affected. "
            "'Open' is as of the data snapshot."
        ),
    }


def search_complaints(problem: str, block_address: str) -> dict:
    """Search city housing records by meaning for open residential hazards on a block.

    Args:
        problem: The tenant's problem in plain words, e.g. "no hot water for a week".
        block_address: 100-block and street, e.g. "1300 block St Nicholas Avenue".

    Returns:
        status "ok" with matches ranked by similarity (0 to 1), records elsewhere in
        the same census tract, and similar records excluded with the reason.
        status "no_open_records_on_block" if nothing eligible is on that block.
        status "error" with error_type if the input or the query failed.
        Similarity ranks records; it does not prove a record describes the problem.
    """
    if not problem.strip() or not re.match(r"\s*\d+", block_address):
        return {"status": "error", "error_type": "invalid_input",
                "message": "Need a problem description and a 100-block address."}
    try:
        _, project = google.auth.default()
        client = bigquery.Client(
            project=os.getenv("GOOGLE_CLOUD_PROJECT", project), location="US"
        )
        job = client.query(
            _SEARCH_SQL,
            job_config=bigquery.QueryJobConfig(
                query_parameters=[
                    bigquery.ScalarQueryParameter("problem", "STRING", problem[:2000])
                ],
                maximum_bytes_billed=10**9,
            ),
        )
        rows = [dict(r) for r in job.result(timeout=60)]
    except Exception as exc:  # noqa: BLE001 - the agent needs a typed result
        return {"status": "error", "error_type": "search_failed", "message": str(exc)[:300]}
    return classify(rows, block_address, limit=8)
