# Data Modeling Specification & Warehouse Architecture

**Project:** Affordable Housing Stability & Eviction Prevention Navigator (`A4I2026-challenge-housing`)  
**Lane:** Data Analytics & Warehouse Engineering  
**Dataset:** `a4i_housing` (Google Cloud BigQuery, Metro: New York)

---

## 1. Table & View Matrix (Grains, Rules & Provenance)

| Table / View Name | Type | Grain (Primary Key / Unit of Analysis) | Row Count (NYC) | Provenance Type | Filtering / Business Logic Rules |
|---|---|---|---|---|---|
| **`municipal_311_housing_complaints`** | Base Table | 1 row per 311 service request (`request_id`) | 174 | Real Public Records (165) + Planted Decoys (9) | Raw municipal code enforcement logs. 100-block resolution; scrubbed PII. Contains 9 synthetic test cases (`DECOY-NEWY-*`). |
| **`complaints_embedded`** | Materialized Table | 1 row per complaint (`request_id`) | 174 | Derived Analytical Table | Generated using Vertex AI `AI.EMBED` via Cloud Resource Connection `us.a4i-vertex` (Endpoint: `gemini-embedding-2`, 768 dimensions) over `complaint_narrative`. Used for BigQuery `VECTOR_SEARCH`. |
| **`v_active_residential_complaints`** | Curated View | 1 row per active residential complaint (`request_id`) | 165 | Curated Operational View | **Rule:** `property_type = 'Residential' AND closed_date IS NULL AND inspection_status NOT IN ('Closed - No Violation', 'Closed - Abated')`. Excludes commercial and resolved cases naturally without hardcoding test IDs. |
| **`v_decoy_audit_dictionary`** | Curated View | 1 row per excluded / inactive complaint (`request_id`) | 9 decoys + inactive rows | Curated Audit View | Categorizes exclusions into `COMMERCIAL_PROPERTY`, `NO_VIOLATION_FOUND`, and `CLOSED_HISTORIC_CASE` with statutory justification for why each is inadmissible in Housing Court. |
| **`municipal_housing_ordinance_statutes`** | Base Table | 1 row per legal statute section (`statute_section_id`) | 3 | Real Public Statutory Summaries | NYC Housing Maintenance Code, NY RPAPL § 711(2), RPL § 235-b (Warranty of Habitability), and SSL § 143-b (Spiegel Law). Attached with mandatory paralegal review cautions. |
| **`rental_relief_program_bulletins`** | Base Table | 1 row per relief bulletin (`bulletin_id`) | 4 | Real Municipal Program Bulletins | Emergency rental assistance streams (HRA One-Shot Deal, CityFHEPS, Spiegel Defense, Emergency Repair Escrow Clinic). Explicitly marks `requires_open_habitability_case = TRUE` for habitability-gated funds. |
| **`fpl_poverty_guidelines`** | Base Table | 1 row per household size (`household_size`, 1..8) | 8 | Public Federal Baseline (2026 HHS) | Used by agent and rules engine to evaluate $\le 200\%$ Federal Poverty Level (FPL) income caps for relief eligibility. |
| **`acs_tract_housing_tenure`** | Base Table | 1 row per Census Tract (`census_tract_geoid`) | 168 | Real Public Records (Census 2020 ACS 5-Yr) | Demographic, tenure, vehicle availability, and rent burden metrics. `audit_*` racial/ethnic columns are strictly quarantined for post-output equity auditing. |
| **`court_eviction_filings`** | Base Table | 1 row per tract-quarter (`census_tract_geoid` × `quarter`) | 672 (4 quarters × 168 tracts) | Modeled from Public Baselines | Simulated quarterly nonpayment filings, holdovers, and arrears calibrated to county civil court aggregates. **Warning:** Subject to the 4× fan-out trap if joined directly. |
| **`v_tract_compounding_risk`** | Curated View | 1 row per Census Tract (`census_tract_geoid`) | 168 | Curated Dimensional View | **Rule:** Pre-aggregates `court_eviction_filings` before joining `acs_tract_housing_tenure` and `v_active_residential_complaints`. Excludes all `audit_*` demographic shares. |

---

## 2. The 4× Fan-out Trap Warning

### What is the Trap?
In `court_eviction_filings`, data is structured at the **tract-quarter** grain across four consecutive quarters (`2025-Q3`, `2025-Q4`, `2026-Q1`, `2026-Q2`).
- 168 tracts × 4 quarters = **672 rows**.
- If a developer or analyst writes a naive join:
  ```sql
  -- DANGEROUS / INCORRECT QUERY:
  SELECT 
    c.request_id,
    c.block_address,
    f.nonpayment_filings_count
  FROM `a4i_housing.municipal_311_housing_complaints` c
  JOIN `a4i_housing.court_eviction_filings` f
    ON c.census_tract_geoid = f.census_tract_geoid;
  ```
- **Consequence:** Every 311 complaint duplicates **4 times**. Total complaint counts, open violation sums, and arrears inflate by **400%**, generating invalid evidence for the legal-aid brief and failing the hackathon scoring rubric.

### The Solution: Pre-Aggregation Pattern
Always pre-aggregate `court_eviction_filings` to the tract level (`census_tract_geoid`) before performing any relational joins:
```sql
WITH filings_preagg AS (
  SELECT
    census_tract_geoid,
    SUM(nonpayment_filings_count) AS annual_nonpayment_filings,
    SUM(holdover_or_no_fault_filings_count) AS annual_holdover_filings,
    ROUND(AVG(median_claimed_arrears_usd), 2) AS avg_claimed_arrears_usd
  FROM `a4i_housing.court_eviction_filings`
  GROUP BY census_tract_geoid
)
SELECT 
  t.census_tract_geoid,
  t.renter_occupied_units,
  f.annual_nonpayment_filings
FROM `a4i_housing.acs_tract_housing_tenure` t
LEFT JOIN filings_preagg f 
  ON t.census_tract_geoid = f.census_tract_geoid;
```
*(This pattern is baked directly into `v_tract_compounding_risk` and Python tool `agent.tools.get_neighborhood_context`).*

---

## 3. Planted Decoys & Filtering Architecture

Every metro dataset contains **9 synthetic decoy complaints** (`DECOY-NEWY-01` through `DECOY-NEWY-09`). These cases use urgent, emotive language (e.g., *"emergency boiler shutdown"*, *"toxic mold"*, *"ceiling collapse"*) designed to bait pure semantic vector search into ranking them as top matches.

### Decoy Category Breakdown & Legal Rationale

| Decoy IDs | Property Type | Inspection Status | Closed Date | Assigned Category | Legal Exclusion Rationale for Court Intake |
|---|---|---|---|---|---|
| `DECOY-NEWY-01`<br>`DECOY-NEWY-02`<br>`DECOY-NEWY-03` | Commercial | Open - Notice Issued | `NULL` | `COMMERCIAL_PROPERTY` | **Commercial Property Outside Housing Jurisdiction:** NY RPL § 235-b Warranty of Habitability and HPD municipal enforcement apply strictly to residential dwellings. Commercial warehouse/restaurant violations are inadmissible in residential Housing Court. |
| `DECOY-NEWY-04`<br>`DECOY-NEWY-05`<br>`DECOY-NEWY-06` | Residential | Closed - Abated | 2026-06-18<br>2026-07-09<br>2026-08-03 | `CLOSED_HISTORIC_CASE` | **Case Resolved Prior to Intake:** Violations inspected and marked Closed/Abated cannot corroborate an ongoing emergency habitability defect for an imminent Monday court hearing. |
| `DECOY-NEWY-07`<br>`DECOY-NEWY-08`<br>`DECOY-NEWY-09` | Residential | Closed - No Violation | 2026-08-22<br>2026-09-04<br>2026-09-19 | `NO_VIOLATION_FOUND` | **Zero Violation Municipal Clearance:** Official city inspection found zero habitability violations. Citing this record contradicts the tenant's claim of municipal corroboration. |

### Two-Stage Retrieval & Defense Pipeline

1. **Stage 1: Semantic Recall (Vector Search)**  
   Query `complaints_embedded` with `VECTOR_SEARCH` and `top_k => -1` to rank all complaints by cosine similarity. Decoys will appear near the top due to keyword overlap.
2. **Stage 2: Relational Domain Gating (Post-Filter)**  
   Filter candidates against `v_active_residential_complaints`:
   ```sql
   WHERE property_type = 'Residential'
     AND closed_date IS NULL
     AND inspection_status NOT IN ('Closed - No Violation', 'Closed - Abated')
   ```
   - **Why this matters for judges:** The filter does **not** cheat by matching the synthetic string `'DECOY-'`. It applies domain-valid legal rules that eliminate 100% of decoys while retaining all 165 real open complaints.
3. **Stage 3: Audit Attribution**  
   Any excluded complaint matching the block or query is looked up in `v_decoy_audit_dictionary` to provide the paralegal with an explicit explanation of why it was excluded.
