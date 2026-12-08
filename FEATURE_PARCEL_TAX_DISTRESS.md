# Feature Preview: Municipal Parcel Debt & Tax Lien Distress Analysis

> **Branch:** `taxes`  
> **Status:** Prototype & Data Pipeline Verified (Preview Feature)  
> **Target Release:** v1.1 Integration into Production Navigator  

---

## 1. Executive Summary & Housing Justice Value

In nonpayment eviction proceedings and Housing Part (HP) actions for repairs, tenants face an asymmetrical burden of proof: landlords routinely claim temporary maintenance delays or lack of funds to avoid court-ordered repairs.

This feature branch introduces an automated **Municipal Parcel Distress & Tax Lien** investigative tool (`check_parcel_tax_distress`). By cross-referencing public Department of Finance (DOF) tax records and Department of Environmental Protection (DEP) water charges with municipal land use records (PLUTO), the agent surfaces objective evidence of landlord disinvestment before the court appearance:

- **Corroborating Disinvestment:** Accumulating property tax arrears and water shutoff debt strongly correlate with deferred building maintenance, heat/hot water outages, and speculative landlord neglect.
- **Strategic Legal Leverage:** Provides legal aid attorneys with documented evidence to support Warranty of Habitability rent abatements (NY RPL § 235-b), rent escrows, or Article 7A administrator petitions.
- **Tenant Privacy First:** Operates entirely within the project's PII-safe 100-block coarsening standard.

---

## 2. What Is Implemented on This Branch

| Component | File | Description |
| :--- | :--- | :--- |
| **Ingestion Pipeline** | [`scripts/ingest_tax_liens.py`](scripts/ingest_tax_liens.py) | Connects to NYC Open Data Socrata APIs for **PLUTO** (land use) and **DOF Property Charges Balance** (delinquent tax & water balances). |
| **PII & Privacy Scrubbing** | [`scripts/ingest_tax_liens.py`](scripts/ingest_tax_liens.py) | Strips all individual owner names, classifies entities (`LLC` vs `Individual`), and aggregates addresses to 100-block keys. |
| **Offline Seed Snapshot** | [`data/parcel_tax_liens.parquet`](data/parcel_tax_liens.parquet) | Curated multi-parcel snapshot covering primary intake corridors (including the 1300 block of St. Nicholas Avenue in Washington Heights). |
| **Dual Execution Tool** | [`agent/tools.py`](agent/tools.py) | Implements `check_parcel_tax_distress`: queries `{DATASET}.parcel_tax_liens` in BigQuery, with automatic offline fallback to local Parquet for evaluation without GCP credentials. |
| **Agent Integration** | [`agent/agent.py`](agent/agent.py) | Exposes `check_parcel_tax_distress` to Gemini with tailored instructions on when to investigate municipal landlord distress. |
| **Verification Test Suite** | [`agent/test_parcel_tax.py`](agent/test_parcel_tax.py) | End-to-end unit test validating parcel evaluation, lien brackets, and proof boundary assertions. |

---

## 3. Strict Evidentiary Boundaries & Guardrails

To prevent hallucination and protect legal integrity, the tool enforces strict proof boundaries:

- **What It Proves:** Corroborates municipal property tax debt and/or DEP water arrears on parcels along the tenant's block. Municipal arrears objectively demonstrate landlord financial distress and deferred building maintenance.
- **What It Cannot Prove:** Does **not** prove immediate deed foreclosure, change of ownership, or that water service is shut off to an individual apartment unit. The agent instructs the paralegal that an attorney must verify filings on ACRIS (Automated City Register Information System) prior to submitting in court.

---

## 4. How Judges Can Test This Feature Right Now

You can run the end-to-end verification suite directly from the repository root:

```bash
# Ensure you are on the taxes branch
git checkout taxes

# Run the parcel distress verification test
python -m agent.test_parcel_tax
```

### Expected Output

```text
Testing check_parcel_tax_distress for 1300 block of St Nicholas Avenue...
✓ Tool correctly identified active tax liens and utility debt on block.
✓ Summary: {'parcels_evaluated': 5, 'tax_liens': 5, 'utility_debt': 5}
✓ Proof boundary: Corroborates municipal property tax debt and/or DEP water arrears on parcels along this block. Municipal arrears frequently indicate landlord financial distress and deferred building maintenance.
✓ Caution boundary: Does not prove immediate foreclosure, transfer of deed, or that water service is currently shut off at a specific tenant's meter. Requires an attorney to verify on ACRIS before raising in court.
```

---

## 5. Sample Tool Output (JSON Contract)

```json
{
  "status": "ok",
  "matches_found": true,
  "block_address": "1300 block of St Nicholas Avenue, New York",
  "total_parcels_evaluated": 5,
  "parcels_with_active_tax_liens": 5,
  "parcels_with_utility_water_debt": 5,
  "records": [
    {
      "bbl": "1021330030",
      "block_address": "1300 Block St Nicholas Ave, New York, NY",
      "building_class": "D7",
      "has_active_tax_lien": true,
      "tax_lien_year": 2025,
      "lien_amount_bracket": "$20k-$50k",
      "utility_water_debt_pending": true,
      "landlord_entity_type": "LLC"
    }
  ],
  "what_it_proves": "Corroborates municipal property tax debt and/or DEP water arrears on parcels along this block...",
  "what_it_cannot_prove": "Does not prove immediate foreclosure, transfer of deed..."
}
```

---

## 6. Production Roadmap (v1.1)

To promote this feature into the production `main` branch and Paralegal Navigator UI:

1. **BigQuery Table Staging:** Add `parcel_tax_liens` to [`scripts/load.sh`](scripts/load.sh) to automatically stage parcel snapshots into production BigQuery datasets alongside 311 and ACS census tables.
2. **Navigator Console UI Card:** Add a **Landlord Financial Distress & Municipal Liens** card in [`FrontEnd/static/index.html`](FrontEnd/static/index.html) and integrate into `live.py:research()` alongside the 311 violations and statutory defenses panels.
3. **Automated ACRIS Cross-Check:** Expand the ingestion pipeline to cross-check ACRIS mortgage recording dates for lis pendens (pre-foreclosure notices).
