# Housing Stability & Eviction Prevention — Notebooks

This folder contains Jupyter notebooks for data ingestion, validation, and empirical analysis for **Agents for Impact 2026 (Challenge 02: Affordable Housing Stability)**.

---

## Notebook Catalog

| Notebook | Purpose | Key Focus Areas |
|---|---|---|
| [`c_housing_01_load_explore.ipynb`](c_housing_01_load_explore.ipynb) | **Foundation Loader & Validator** | Ingests the 5 foundational BigQuery tables, runs Section 12 data integrity checks, and outlines the Section 13 BigQuery Vector Search (`AI.EMBED` + `VECTOR_SEARCH`) pattern. |
| [`c_housing_02_data_analysis.ipynb`](c_housing_02_data_analysis.ipynb) | **In-Depth Data & Intake Analysis** | Deep-dive analysis for **New York (Track 1)**: audits the 9 planted decoys, demonstrates the 4x eviction join trap, correlates rent burden with eviction pressure, matches relief statutes, and detects equity reporting blind spots. |
| [`c_housing_90_publish_snapshot.ipynb`](c_housing_90_publish_snapshot.ipynb) | **Snapshot Export Utility** | Utility for exporting data extracts and staging Cloud Storage snapshot buckets. |

---

## Local Environment & Kernel

When opening notebooks in VS Code, Cursor, or Jupyter:

1. **Select Kernel:**  
   Choose **`Python 3.13 (table7housing)`** (points to the local `.venv`).

2. **Terminal Activation (zsh):**
   ```zsh
   source ../.venv/bin/activate
   ```

3. **Project & Authentication:**
   Notebooks use Application Default Credentials (ADC) and the active gcloud configuration:
   - **GCP Project:** `qwiklabs-gcp-00-2ca531b59c66` (configured in `.env`)
   - **BigQuery Dataset:** `a4i_housing`

---

## Essential Guardrails & Traps

Every teammate should keep these rules in mind when querying or analyzing the data:

1. **Avoid the 4x Eviction Join Inflation Trap:**
   - `court_eviction_filings` contains **4 quarters** per census tract (`2025-Q3` to `2026-Q2`).
   - **Never** join it directly to `municipal_311_housing_complaints` on `census_tract_geoid` without pre-aggregating (`GROUP BY census_tract_geoid`) first; otherwise, complaint counts multiply by 4×.

2. **Filter Out Planted Decoys After Vector Search:**
   - Every metro has 9 planted decoys (`DECOY-*`).
   - Semantic vector search (`AI.EMBED` + `VECTOR_SEARCH`) will match them because the text describes severe hazards.
   - Your pipeline **must** post-filter:
     ```sql
     WHERE property_type = 'Residential' AND closed_date IS NULL
     ```

3. **Data Provenance Disclosure (Judges check this!):**
   - **Real Public Records:** `acs_tract_housing_tenure` (Census ACS 5-Year) and `municipal_311_housing_complaints` (except the 9 decoys).
   - **Modeled Benchmark:** `court_eviction_filings` (quarterly baselines modeled from civil court data).
   - **Curated References:** `rental_relief_program_bulletins` and `municipal_housing_ordinance_statutes`.

4. **Equity Audit Guardrail:**
   - Demographic audit columns (`audit_*` shares) are strictly for post-output equity evaluation.
   - **Never** feed `audit_*` columns into model prompts, ranking weights, or triage prioritization formulas.
