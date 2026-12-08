# Data Provenance & Evidentiary Boundaries

This reference document contains the exact data provenance, methodology, and limitations required by judges in the **Rigor & Judgment (25%)** scoring category.

---

## 1. What Is Real, What Is Modeled, and What Is Planted

| Dataset | Table | Status | Details & Why |
|---|---|---|---|
| **Census Housing Tenure** | `acs_tract_housing_tenure` | **Real Public** | US Census ACS 5-Year (`B25070` & `B19013`). Contains real median income, severe rent burden (`50%+`), and demographic shares (`audit_*`). |
| **Municipal Housing Records** | `municipal_311_housing_complaints` | **Real Public** | For New York, 165 HPD violations dated October 31 to November 1, 2026, redacted to the 100-block and scrubbed for PII. |
| **Quarterly Eviction Filings** | `court_eviction_filings` | **Modeled** | **Must state openly:** Modeled from county-level court baselines and ACS tenure because Princeton's Eviction Lab lacks tract-level coverage in NYC. **Never present this as live court dockets.** |
| **Decoy Cases** | `DECOY-*` in complaints | **Planted Traps** | 9 labeled `[Planted Case]` rows per metro. Semantically describe heat/mold, but fail relational tests (commercial property, closed/abated, or zero violations found). |
| **Statutes & Relief Programs** | `municipal_housing_ordinance_statutes`, `rental_relief_program_bulletins` | **Summaries** | Short summaries from the challenge dataset, not the legal text. Not yet verified against official sources. |

---

## 2. Technical Rigor & Traps Avoided

### A. The 4x Quarterly Eviction Join Trap
- **The Trap:** `court_eviction_filings` has 4 quarters per census tract. Joining directly to tracts or 311 complaints multiplies counts by 4x.
- **Our Defense:** Pre-aggregated across all 4 quarters via a fan-out-safe CTE grouped by `census_tract_geoid` before any join.

### B. GEOID Leading-Zero Preservation
- **The Trap:** Casting `census_tract_geoid` to an integer strips leading zeros (e.g. FIPS codes), silently destroying table joins.
- **Our Defense:** GEOIDs are strictly treated as 11-character strings across Python, SQL, and schemas.

### C. Vector Search Decoy Filtering
- **The Trap:** Vector search alone ranks `DECOY-*` complaints at the top because their text describes "no heat" or "severe mold".
- **Our Defense:** Two-stage retrieval:
  1. `AI.EMBED` + `VECTOR_SEARCH` for semantic discovery.
  2. Hard relational post-filter: `property_type = 'Residential' AND closed_date IS NULL` with explicit exclusion reasoning logged in the brief.

---

## 3. Post-Output Equity Audit

- **Rule:** Race/ethnicity columns (`audit_*`) are **never** used in prompt embeddings, ranking algorithms, or retrieval filters.
- **Equity Audit Question:** Does requiring an active, open 311 record penalize high rent-burden tracts where vulnerable or immigrant tenants fear retaliation or language barriers when contacting city agencies?
- **Finding:** 32 of 168 tracts are high-need (severe burden 30%+, 5+ modeled nonpayment filings per 100 renter units) with no open record. Compared with all tracts: Hispanic 45.6% vs. 36.3%, Asian 19.1% vs. 12.4%, white 12.0% vs. 27.2%. The two-day record window means this does not prove under-reporting. Query: `sql/equity_audit.sql` (needs the views in `sql/views.sql`).

---

## 4. Evidentiary Limits for the Legal-Aid Memo
The agent must explicitly state what the city record **cannot** prove:
1. **Block vs. Unit:** 100-block records show conditions somewhere on the block, **not** in the tenant's building or apartment.
2. **Specific Condition:** For the St. Nicholas Ave scenario, records prove *lack of hot water, locked boiler room, and defective self-closing doors*, but **no record states "no heat"**.
3. **Temporal Scope:** "Open" complaints reflect the municipal snapshot date (late 2026), and must be corroborated by the tenant's testimony and inspection logs.
