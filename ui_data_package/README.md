# UI Data Layer & Navigator Integration Guide

This guide describes the data architecture, table schemas, views, and pre-packaged JSON artifacts for the **Tenant Stabilization Navigator UI**.

---

## 1. Architecture Overview: How the Agent & UI Use the Data Tables

The project uses a clean separation between **Operational Data (BigQuery)**, **Agent Tools (ADK/Python)**, and **UI Presentation (Cards/Dossier)**:

```
+-----------------------------------------------------------------------------------------+
|                                    BIGQUERY DATASET                                     |
|                                    (a4i_housing)                                        |
+-----------------------------------------------------------------------------------------+
|  Real Public Data:                                                                      |
|    • acs_tract_housing_tenure (Census 2020 ACS - 168 NYC tracts)                        |
|    • municipal_311_housing_complaints (165 real NYC HPD records + 9 decoys)             |
|    • municipal_housing_ordinance_statutes (NY RPL § 235-b, Spiegel Law, etc.)          |
|    • rental_relief_program_bulletins (One-Shot Deal, CityFHEPS, Spiegel Defense, etc.) |
|    • fpl_poverty_guidelines (2026 HHS Poverty Thresholds by Household Size)             |
|  Modeled Baseline:                                                                      |
|    • court_eviction_filings (Quarterly modeled nonpayment filings; 4 quarters/tract)    |
|  Vector Materialization:                                                                |
|    • complaints_embedded (Precomputed 768-dim embeddings via gemini-embedding-2)       |
+-------------------------------------------+---------------------------------------------+
                                            |
                                            v
+-----------------------------------------------------------------------------------------+
|                                  BIGQUERY CURATED VIEWS                                 |
+-----------------------------------------------------------------------------------------+
|  1. v_active_residential_complaints:                                                    |
|     Clean open residential violations (165 rows). Commercial, Closed, and No Violation |
|     cases naturally filtered out without hardcoding test IDs.                           |
|                                                                                         |
|  2. v_decoy_audit_dictionary:                                                           |
|     Explicit legal rationales for why each decoy cannot be cited in Housing Court.      |
|                                                                                         |
|  3. v_tract_compounding_risk:                                                           |
|     Pre-aggregates 4 quarters of court filings to prevent 4x join inflation.            |
|     Omits audit_* demographics to ensure unbiased operational retrieval.                |
+-------------------------------------------+---------------------------------------------+
                                            |
                                            v
+-----------------------------------------------------------------------------------------+
|                                 PYTHON AGENT TOOLS                                      |
|                                (agent/search.py & agent/tools.py)                       |
+-----------------------------------------------------------------------------------------+
|  • search_complaints(problem, block_address):                                           |
|      Runs VECTOR_SEARCH over complaints_embedded, matches block address,                |
|      and applies domain exclusion rules.                                                |
|  • get_statutes():                                                                      |
|      Queries municipal_housing_ordinance_statutes and attaches mandatory legal cautions.|
|  • check_relief_programs(household_size, annual_income, hearing_date, open_violations):   |
|      Screens income vs. FPL guidelines (<=200%) and checks habitability requirements.   |
|  • get_neighborhood_context(block_address):                                             |
|      Fetches tract rent burden and annual modeled filings from BigQuery.                |
+-------------------------------------------+---------------------------------------------+
                                            |
                                            v
+-----------------------------------------------------------------------------------------+
|                              NAVIGATOR UI PRESENTATION                                  |
+-----------------------------------------------------------------------------------------+
|  • Card 1: Municipal Evidence (HPD violations on 100-block, with boundary caveats)     |
|  • Card 2: Planted Decoy Exclusions (Proof that commercial/closed cases were dropped)   |
|  • Card 3: Relief Fund Matches (Eligible programs and pending verification items)       |
|  • Card 4: Neighborhood Context (Modeled eviction rate vs city baseline)               |
|  • Card 5: Post-Output Equity Disparity (Silent distress vs 311 reporting rates)       |
+-----------------------------------------------------------------------------------------+
```

---

## 2. Pre-Packaged JSON Artifacts for Fast UI Development

If the UI team wants to display rich metrics, charts, or tables without making live BigQuery calls on every render, these pre-queried JSON files are stored in `ui_data_package/`:

### A. `ui_data_package/demo_tracts_context.json`
Contextual neighborhood indicators for our two core demo scenarios:
1. **Tract `36061026100` (1300 block St. Nicholas Ave, Manhattan / Washington Heights):**
   - Renter Units: 3,560
   - Severe Rent Burden (50%+): 26.8%
   - Modeled Annual Nonpayment Filings: 235 (6.6% filing rate)
   - Median Gross Rent: \$1,166
   - No Vehicle Rate: 80.6%
   - Open 311 Violations: 8
2. **Tract `36047026100` (300 block Gates Ave, Brooklyn / Bed-Stuy):**
   - Renter Units: 2,096
   - Severe Rent Burden: 25.76%
   - Modeled Annual Nonpayment Filings: 189 (9.02% filing rate)
   - Open 311 Violations: 9

### B. `ui_data_package/demo_violations.json`
Contains all active HPD violations on the demo blocks:
- **1300 block St. Nicholas Ave:**
  - `NYC-19346146` & `NYC-19346149`: Class C violation § 27-2031 (Provide hot water at all fixtures).
  - `NYC-19346147`: Class C violation § 27-2033 (Locked boiler room door in cellar).
  - `NYC-19346148`: Class C violation (Missing self-closing entrance door hinges).
- **Key Caveat for Paralegal:** Proves hot water failure and boiler access lockout, but *not* room heat specifically.

### C. `ui_data_package/decoy_audit_dictionary.json`
Details all 9 planted decoys with structured categories and legal exclusion rationales:
- `DECOY-NEWY-01, 02, 03`: `COMMERCIAL_PROPERTY` (Commercial retail/bakery/restaurant outside residential housing court jurisdiction).
- `DECOY-NEWY-04, 05, 06`: `CLOSED_HISTORIC_CASE` (Closed - Abated prior to intake; cannot corroborate ongoing emergency for Monday hearing).
- `DECOY-NEWY-07, 08, 09`: `NO_VIOLATION_FOUND` (Inspection completed with zero violations; cannot be cited as municipal proof).

### D. `ui_data_package/equity_audit_summary.json`
The exact demographic disparity comparison across all 168 NYC tracts:
- **Silent Distress Tracts (32 tracts, 73,682 renters):**
  - Severe Rent Burden: **37.92%** (highest in NYC)
  - Modeled Filing Rate: **12.73 per 100 renters** (highest in NYC)
  - Open 311 Complaints: $\le 1$
  - Asian Renter Share: **19.06%** (vs 4.55% in high-311 tracts)
- **Citywide Overall (168 tracts, 437,111 renters):**
  - Severe Rent Burden: **25.25%**
  - Filing Rate: **8.65 per 100 renters**

---

## 3. UI Component Mapping (Suggested Layout)

| UI Element | Data Source | Key Fields to Render |
|---|---|---|
| **Intake Input Form** | Paralegal User Input | Problem narrative, 100-block address, household size, annual income, hearing date. |
| **Agent Execution Trace** | ADK Planner Thoughts | Step-by-step tool execution stream (`search_complaints`, `get_statutes`, `check_relief_programs`). |
| **Municipal Evidence Card** | `search_complaints` / `demo_violations.json` | Request ID badge, HPD Class (A/B/C), Violation Narrative, Address, "What this proves / cannot prove" callout. |
| **Decoy Filter Badge** | `v_decoy_audit_dictionary` | "3 Commercial Excluded", "3 Closed Excluded", "3 Zero-Violation Excluded". |
| **Relief Programs Card** | `check_relief_programs` | Program Name, Agency, Income Screen (`within_cap`), Habitability Requirement status, Verification Checklist. |
| **Neighborhood Risk Badge** | `get_neighborhood_context` | Severe Rent Burden %, Modeled Filing Rate per 100 renters, Provenance notice (`[Modeled]` court baseline). |
| **Equity Audit Modal / Tab** | `equity_audit_summary.json` | Comparison chart of Silent Distress vs 311 Reporting Tracts. |
| **Final Brief Export** | Agent Output | Formatted Attorney Intake Memo (Markdown/PDF export). |
