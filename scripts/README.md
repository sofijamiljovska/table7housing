# scripts/

Headless CLI automation and vector embedding scripts for the **Affordable Housing Stability & Eviction Prevention Navigator** (Agents for Impact 2026 — Team 107).

---

## Files in this folder

| Script | Purpose | When to run |
|---|---|---|
| [`load.sh`](load.sh) | Headless CLI loader and verification suite that stages GeoParquet files into BigQuery (`a4i_housing`) | Initial setup or whenever switching/reloading metros |
| [`embed_complaints.sql`](embed_complaints.sql) | BigQuery SQL script that computes 3072-dim text embeddings on 311 narratives using `AI.EMBED` and Vertex AI `gemini-embedding-2` | Run immediately after loading data with `load.sh` |

---

## Complete 2-Step BigQuery Setup

### Step 1: Load the Metro Data (`load.sh`)
From the **root of the repo**, in Cloud Shell:

```bash
bash scripts/load.sh new-york          # loads New York City (Team 107 target metro)
```

Other available commands:
```bash
bash scripts/load.sh                   # loads San Francisco, CA (default)
bash scripts/load.sh chicago           # Chicago, IL
bash scripts/load.sh "Baton Rouge"     # Baton Rouge, LA
bash scripts/load.sh --list            # show every pre-staged metro
bash scripts/load.sh --help            # usage
```

`load.sh` reaches the same verified end state as `notebooks/c_housing_01_load_explore.ipynb`: all five tables loaded with native `GEOGRAPHY` columns (`tract_geom`, `property_geom`), leading-zero-safe 11-digit tract GEOIDs, and scrubbed 311 narratives in dataset `a4i_housing`.

Every table is fully replaced (`--replace`), never appended to, making it safe to re-run.

#### What `load.sh` verification checks:
- **4× quarterly eviction structure (`court_eviction_filings`)**: Confirms four quarters per tract to guard against join inflation.
- **Open residential 311 mix**: Verifies open residential complaint counts.
- **9 planted `DECOY-*` cases**: Verifies the 3 Commercial + 3 Closed/Abated + 3 No Violation test cases are intact.

---

### Step 2: Generate Vector Embeddings (`embed_complaints.sql`)
After tables are loaded, run `embed_complaints.sql` to populate `a4i_housing.complaints_embedded`:

```bash
bq query --use_legacy_sql=false < scripts/embed_complaints.sql
```

#### How it works:
- Uses BigQuery's native `AI.EMBED` function.
- Connects to Vertex AI via connection `us.a4i-vertex`.
- Model endpoint: `gemini-embedding-2`.
- Outputs 3072-dimensional vector embeddings into `a4i_housing.complaints_embedded`.
- **Prerequisite**: Ensure the `us.a4i-vertex` Cloud Resource connection exists and its service account has been granted the `roles/aiplatform.user` IAM role (see Section 13 of `notebooks/c_housing_01_load_explore.ipynb`).
- Re-run this script after any reload of `municipal_311_housing_complaints`.
