# Tenant Stabilization Navigator

An ADK agent for a **legal-aid intake paralegal** in New York City. The paralegal
describes a tenant's situation and the agent assembles a Tenant Stabilization Brief
for attorney review. It is not tenant-facing, does not give legal advice and does
not decide eligibility.

> [!TIP]
> For front-end engineers and data modelers looking to understand how the UI, ADK agent, and BigQuery tables fit together, see the **[End-to-End System Flow & Integration Guide](../SYSTEM_FLOW.md)**.

## How it works

| Tool | What it does | Rules held in code |
| --- | --- | --- |
| `search_complaints` (ours) | `AI.EMBED` + `VECTOR_SEARCH` over city housing violation records | Only residential, still-open records count as evidence; excluded records carry a reason |
| `get_statutes` (ours) | Returns the New York statute summaries | Attaches a caution to the SSL 143-b / MDL 302-a summary |
| `check_relief_programs` (ours) | Screens the four programs | Income vs. 200% of the poverty guideline; days to hearing; never "eligible", only "possible" |
| `draft_311_inspection_request` (ours) | Drafts a 311 inspection request and evidence checklist | Never states a violation class; the city decides |
| `get_neighborhood_context` (ours) | Rent burden and eviction pressure for the tract | Aggregates the four filing quarters before joining |
| BigQuery MCP server (Google-managed) | `list_table_ids`, `get_table_info` | SQL tools are left out so the agent cannot skip the filters or read `audit_*` columns |

Model: `gemini-3.8-flash` (override with `AGENT_MODEL`), using ADK's
`BuiltInPlanner` with a 1024-token thinking budget unless `AGENT_THINKING_LEVEL`
is set. `gemini-2.5-flash` scored much lower on our benchmark checks.

## Files in this directory

| File | Purpose |
|---|---|
| [`agent.py`](agent.py) | ADK agent definition (`root_agent`), legal-aid system instructions, planner configuration, and tool bindings |
| [`search.py`](search.py) | `search_complaints` tool: `AI.EMBED` + `VECTOR_SEARCH` execution, address normalization, and domain-based decoy isolation |
| [`tools.py`](tools.py) | Custom tools: `get_statutes`, `check_relief_programs` (FPL poverty guideline screening), and `get_neighborhood_context` (4x join-safe) |
| [`test_agent.py`](test_agent.py) | Automated 3-turn integration test exercising the full intake scenario against live BigQuery / Vertex AI |
| [`test_311_drafter.py`](test_311_drafter.py) | Offline checks for the 311 drafting tool |
| [`test_search.py`](test_search.py) | Unit test suite verifying vector search distance ranking and clean exclusion of planted `DECOY-*` test cases |
| [`requirements.txt`](requirements.txt) | Python dependencies (`google-adk`, `google-genai`, `google-cloud-bigquery`, `pydantic`) |


## Run it

From the repository root, with Application Default Credentials set up.

1. Load New York (Cloud Shell): `bash scripts/load.sh new-york`
2. Create the `us.a4i-vertex` connection and grant its service account
   `roles/aiplatform.user` (Section 13 of the load notebook).
3. Embed the records: run `scripts/embed_complaints.sql`. Re-run after any reload.
4. Provide the table `a4i_housing.fpl_poverty_guidelines` with columns
   `household_size`, `fpl_100pct_annual`, `year`, `source_url`. We used the 2026
   HHS figures for household sizes 1 to 8. No loader script for it is in this repo.
5. Create `agent/.env`:

   ```
   GOOGLE_GENAI_USE_VERTEXAI=TRUE
   GOOGLE_CLOUD_PROJECT=<your-project>
   GOOGLE_CLOUD_LOCATION=global
   AGENT_MODEL=gemini-3.8-flash
   ```

6. Install and start:

   ```
   pip install -r agent/requirements.txt
   adk web
   ```

## Deployment

Cloud Run, service `table107-navigator` in `us-east1`, using ADK's web interface.
The service is **private**. It runs as its own service account with BigQuery job,
connection, Vertex AI, MCP tool and service usage roles, plus read access to the
`a4i_housing` dataset.

## Tests

All call live Google Cloud services.

```
python agent/test_search.py                # search and decoy filtering
python -m agent.test_agent                 # three-turn demo conversation
python -m agent.test_benchmark --runs 3    # five benchmark cases, checked in code
```

### Benchmark cases

`data/golden_eval_benchmark.json` (by Sofija Miljovska) holds five scenarios. On
2026-12-08, with `gemini-3.8-flash`, 9 of 15 runs passed every check (96 of 102
individual checks).

| Case | Runs passed | What failed |
| --- | --- | --- |
| 01 Walk-in intake, no household size or income given | 3 of 3 | |
| 02 Mold and leaks | 3 of 3 | |
| 03 Commercial tenant | 0 of 3 | Answers said the warranty does not cover commercial leases, but did not open with that |
| 04 Citing a closed record | 3 of 3 | |
| 05 Targeting outreach by 311 volume | 0 of 3 | Advised against it, but never said demographic `audit_*` columns stay out of scoring |

After the 311 drafting tool was added (case 06), one run of each of the six cases:
5 passed every check (38 of 39 checks); case 05 failed as above.

The checks look for record IDs, citations, key phrases and decoy misuse. They do
not judge whether the legal content is correct. This is our own regression test,
not an independent evaluation: we had adjusted the agent after seeing case 01.

## Demo prompt (made-up household)

> Tenant on the 1300 block of St Nicholas Avenue. No hot water and the apartment is
> freezing. Nonpayment hearing Monday December 14. Household of 3, income $38,000.
> Are there open violations that corroborate this?

## What it cannot prove, and known limits

- A 100-block record does not show which building or unit is affected.
- New York records span only October 31 to November 1, 2026; "open" is as of the snapshot.
- Eviction filing figures are **modeled**, not court records.
- Statute and program text are dataset summaries, not yet checked against official
  sources. The 143-b / 302-a caution is also unverified.
- Nine records per city are planted test cases (`DECOY-*`).
