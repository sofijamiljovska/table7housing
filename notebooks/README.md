# notebooks/

Interactive data loading, exploration, and validation notebooks for the **Affordable Housing Stability & Eviction Prevention Navigator** (Agents for Impact 2026 — Team 107).

---

## Notebooks in this folder

| Notebook | Audience | Purpose | Runtime |
|---|---|---|---|
| [`c_housing_01_load_explore.ipynb`](c_housing_01_load_explore.ipynb) | **Judges, Evaluators & Developers** | Step-by-step data loading, PII scrubbing, 4x join-trap verification, equity audit, and validation suite | ~2–3 min |
| [`c_housing_90_publish_snapshot.ipynb`](c_housing_90_publish_snapshot.ipynb) | **Maintainers Only** | Pipeline used to pre-stage and publish multi-metro GeoParquet snapshots to Cloud Storage (`A4I_SNAPSHOT_BUCKET`) | N/A |

---

## Guide to `c_housing_01_load_explore.ipynb` for Evaluators

This is the primary data workbook for the challenge. It filters the pre-staged GeoParquet files from `data/` and stages them into the `a4i_housing` dataset in BigQuery with native `GEOGRAPHY` columns and sanitized 11-digit census tract GEOIDs.

### Key Sections to Inspect for Grading

- **Section 2 — Why Keyword Search Fails**: Demonstrates why traditional substring/BM25 queries miss crucial tenant habitability claims (e.g., searching for "broken radiator" misses "boiler valve whistling, pipes knocking, no steam in unit"), establishing the necessity of semantic vector search (`AI.EMBED` + `VECTOR_SEARCH`).
- **Section 4 — PII Scrubbing**: Applies idempotent regex scrubbing to strip resident names, apartment numbers, street numbers, and vehicle license plates from municipal 311 complaint narratives before loading.
- **Section 5 — GEOID Sanitization**: Validates that leading zeros in 11-digit Census tract FIPS codes (e.g., `36061...` for NYC / Manhattan) are strictly preserved as strings, preventing numeric truncation.
- **Section 6 — 4x Quarterly Eviction Grain Trap**: Explains and validates the quarterly structure of `court_eviction_filings` (4 quarters per tract). Demonstrates why pre-aggregating by `census_tract_geoid` is mandatory before joining to 311 complaints to avoid 4x count inflation.
- **Section 11 — Post-Output Equity Audit**: Computes baseline disparity metrics using the `audit_*` demographic columns (`audit_black_share`, `audit_hispanic_share`, etc.). Identifies "silent distress" tracts (severe rent burden $\ge 30\%$, high filing rates, but $\le 1$ open 311 complaints). Confirms `audit_*` columns are strictly excluded from agent scoring or prompts.
- **Section 12 — Automated Verification Suite**: Runs 12 automated checks verifying non-zero row counts, table schemas, geometry types, and the presence of all 9 planted `DECOY-*` test cases.
- **Section 13 — Vertex AI BigQuery Connection**: Sets up the `us.a4i-vertex` Cloud Resource connection for in-database vector embeddings using `gemini-embedding-2`.
- **Section 14 — Diagnostic Summary**: Generates a standardized environment and table status block for troubleshooting and grading verification.

---

## How to Run

### Option A: Google Colab / Vertex AI Workbench (Recommended)
1. Open [`c_housing_01_load_explore.ipynb`](c_housing_01_load_explore.ipynb) in Colab Enterprise or Jupyter.
2. Select runtime: Python 3.10+.
3. Set your `PROJECT_ID` in the configuration cell and run all cells sequentially.

### Option B: Headless CLI Alternative
If you do not have an active Colab or Jupyter runtime, use the equivalent automated shell script:
```bash
bash scripts/load.sh new-york
```
See [`scripts/README.md`](../scripts/README.md) for full script documentation.
