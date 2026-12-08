# End-to-End System Flow & Integration Guide

**Affordable Housing Stability & Eviction Prevention Navigator (Agents for Impact 2026)**  
*A comprehensive guide for Front-End Engineers, Data Modelers, and Agent Developers.*

---

## 1. Executive Summary & Architecture

The **Tenant Stabilization Navigator** is a specialized AI assistant designed for a **legal-aid intake paralegal** or staff attorney. When a tenant walks into a legal-aid clinic facing an emergency housing court eviction hearing (e.g., nonpayment of rent while living with severe heating, hot water, or structural failures), the paralegal inputs the crisis narrative into the application.

The system connects the tenant's narrative to official municipal open data, verifies statutory habitability defenses, screens emergency relief funds, provides neighborhood displacement context, and drafts an attorney-ready **Tenant Stabilization Brief**.

---

### 1.1 The 20-Minute Paralegal Intake Dialogue: 7 Critical Questions

During a typical 20-minute intake window, the paralegal engages the agent with seven rapid-fire questions covering municipal evidence, decoy explainability, local statutes, emergency funds, census risk, under-reporting equity audits, and brief drafting:

| # | What the Paralegal Asks | What Answers It | Underlying Engine / Rigor |
|---|---|---|---|
| **1** | *"Are there open residential habitability complaints near this block matching heat loss or electrical water intrusion?"* | **`search_complaints` tool** | BigQuery `AI.EMBED` + `VECTOR_SEARCH` (`gemini-embedding-2`) filtered to `property_type = 'Residential'` & `closed_date IS NULL` |
| **2** | *"Why did you exclude that severe boiler shutdown complaint on the next block?"* | **Decoy Explainer (`classify`)** | Explains exclusion reasons (`Not residential` or `Closed - Abated`) & catches all 9 planted `DECOY-*` traps |
| **3** | *"Which local statute covers withholding rent or habitability defense for heat and electrical hazards?"* | **`get_statutes` tool** | Matches NYC statutes (NY RPL § 235-b, NYC Admin Code § 27-2005) & attaches mandatory cautions (MDL § 302-a) |
| **4** | *"Which emergency stabilization fund still fits this household, and does it require an open habitability case?"* | **`check_relief_programs` tool** | Screens against 200% Federal Poverty Level ($54,640 for 3) & weights HRA One-Shot Deal for imminent hearings |
| **5** | *"How severe is eviction filing pressure and rent burden in this census tract compared with the rest of the metro?"* | **`get_neighborhood_context` tool** | Joins real Census ACS tenure to pre-aggregated court eviction filings via a safe CTE (avoiding 4× fan-out) |
| **6** | *"Who lives in the tracts our triage rules prioritize, and where might 311 under-reporting blind us?"* | **Post-Output Equity Audit** | Evaluates 32 "Silent Distress" tracts (37.9% severe rent burden, 0 311s) while keeping demographics out of prompts |
| **7** | *"Draft the intake corroboration memo and relief referral packet so the attorney can review it tonight."* | **Gemini Synthesis** | Generates the 7-part **Tenant Stabilization Brief** with cited request IDs, statute citations, and evidentiary limits |

*(See full technical breakdown in [docs/paralegal_intake_workflow.md](file:///Users/sofijamiljovska/Desktop/table7housing/docs/paralegal_intake_workflow.md)).*

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                 FRONT END (UI / CONSOLE)                               │
│                                                                                        │
│   • Intake Form (Address, Crisis Narrative, Household Size, Income, Hearing Date)      │
│   • Corroborated Evidence Board (Class C Violations, Inspector Notes)                  │
│   • Excluded Decoy Drawer (Transparency into rejected near-misses & reasons)           │
│   • 311 Inspection Drafter & Evidence Checklist (For zero-record & uninspected blocks) │
│   • Relief & Defense Matcher (HRA One-Shot Deal, NY RPL § 235-b, Poverty Guideline)   │
│   • Neighborhood Displacement Context (Rent Burden %, Eviction Baselines)              │
│   • Draft Attorney Memo Viewer (Copyable formatted intake brief)                       │
└──────────────────────────────────────────▲─────────────────────────────────────────────┘
                                           │ HTTP / SSE / REST / ADK API
                                           ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                              AGENT ENGINE (Google ADK)                                 │
│                                                                                        │
│   Model: gemini-3.8-flash | Planner: BuiltInPlanner (low/high thinking)                │
│   System Instruction: Legal-Aid Paralegal persona, judicial integrity, caveats        │
│   Entry Point: agent/agent.py -> root_agent                                            │
└───────┬──────────────────┬───────────────────┬───────────────────┬─────────────────────┘
        │                  │                   │                   │
        ▼                  ▼                   ▼                   ▼
┌────────────────┐ ┌────────────────┐ ┌────────────────┐ ┌────────────────┐ ┌────────────────┐
│search_complaints│ │ draft_311_..   │ │  get_statutes  │ │check_relief_.. │ │get_neighborhood│
│(agent/search.py│ │(agent/tools.py)│ │(agent/tools.py)│ │(agent/tools.py)│ │(agent/tools.py)│
└───────┬────────┘ └───────┬────────┘ └───────┬────────┘ └───────┬────────┘ └───────┬────────┘
        │                  │                   │                   │
        ▼                  ▼                   ▼                   ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                           DATA & ANALYTICS LAYER (BigQuery)                            │
│                                                                                        │
│   Dataset: a4i_housing (Project: qwiklabs-gcp-00-2ca531b59c66)                         │
│                                                                                        │
│   1. complaints_embedded             Vector search corpus (3072-dim embeddings)        │
│      ↳ AI.EMBED + VECTOR_SEARCH      Powered by Vertex AI (gemini-embedding-2)         │
│   2. municipal_housing_ordinance_..  Statutory texts (NY RPL § 235-b, NYC Admin Code)  │
│   3. rental_relief_program_bulletins Relief grants (HRA One-Shot Deal, HEAP, etc.)     │
│   4. fpl_poverty_guidelines          2026 HHS Federal Poverty Level thresholds         │
│   5. v_tract_compounding_risk        Pre-aggregated 4-quarter eviction & rent burden   │
│   6. BigQuery MCP Toolset            Google-managed metadata (list_table_ids/info)     │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. End-to-End Data Lifecycle

Here is how data flows from user input to the final brief:

```mermaid
sequenceDiagram
    autonumber
    actor Paralegal as Paralegal (UI)
    participant Agent as ADK Agent (Gemini 3.8 Flash)
    participant SearchTool as search_complaints Tool
    participant StatutesTool as get_statutes Tool
    participant ReliefTool as check_relief_programs Tool
    participant TractTool as get_neighborhood_context Tool
    participant BQ as BigQuery & Vertex AI

    Paralegal->>Agent: Submit Intake (Narrative, 1300 block St Nicholas Ave, $38k, HH size 3, Hearing 2026-12-14)
    
    rect rgb(240, 248, 255)
    Note over Agent,SearchTool: Step 1: Corroborate Municipal Records
    Agent->>SearchTool: search_complaints(problem="no hot water, freezing", block_address="1300 block St Nicholas Ave")
    SearchTool->>BQ: AI.EMBED(@problem) + VECTOR_SEARCH(complaints_embedded)
    BQ-->>SearchTool: Ranked records + Cosine distances
    SearchTool->>SearchTool: Normalize block & post-filter (Residential=TRUE, closed_date IS NULL)
    SearchTool->>SearchTool: Isolate DECOY-* rows with exclusion rationales
    SearchTool-->>Agent: Matches on block (4 Class C), nearby tract matches, excluded decoys
    end

    rect rgb(255, 250, 240)
    Note over Agent,StatutesTool: Step 2: Retrieve Statutory Defenses
    Agent->>StatutesTool: get_statutes()
    StatutesTool->>BQ: SELECT * FROM municipal_housing_ordinance_statutes WHERE metro_area = 'New York'
    StatutesTool->>StatutesTool: Attach statutory caution to STAT-NY-03 (MDL 302-a / SSL 143-b)
    StatutesTool-->>Agent: Statutory citations, titles, summaries, cautions
    end

    rect rgb(240, 255, 240)
    Note over Agent,ReliefTool: Step 3: Screen Emergency Relief Programs
    Agent->>ReliefTool: check_relief_programs(household_size=3, annual_income_usd=38000, hearing_date="2026-12-14", open_violations_on_block=true)
    ReliefTool->>BQ: SELECT * FROM fpl_poverty_guidelines WHERE household_size = 3
    ReliefTool->>ReliefTool: Evaluate income <= 200% FPL ($51,640) & calculate days to hearing (6 days)
    ReliefTool-->>Agent: Screening result: "within_cap", 4 programs with confirmation checklists
    end

    rect rgb(255, 245, 245)
    Note over Agent,TractTool: Step 4: Compounding Neighborhood Risk
    Agent->>TractTool: get_neighborhood_context(block_address="1300 block St Nicholas Ave")
    TractTool->>BQ: Query pre-aggregated 4-quarter eviction filings & ACS rent burden
    TractTool-->>Agent: Severe rent burden %, annual filings, tract rate vs city baseline
    end

    rect rgb(245, 245, 255)
    Note over Agent,Paralegal: Step 5: Synthesize Brief & Memo
    Agent->>Agent: Apply Trustworthiness Boundaries (what record proves vs cannot prove)
    Agent-->>Paralegal: Return 7-section Tenant Stabilization Brief & Draft Attorney Memo
    end
```

---

## 3. Data Layer: Tables, Views, and Pre-aggregations

The analytical database is hosted in Google Cloud BigQuery:
* **GCP Project:** `qwiklabs-gcp-00-2ca531b59c66`
* **Dataset:** `a4i_housing`

### The Foundation Tables

| Table / Asset | Grain / Type | Provenance | Critical Developer Rules |
| :--- | :--- | :--- | :--- |
| `complaints_embedded` | 1 row per 311 complaint (with `embedding` vector) | Real NYC Open Data (anonymized to 100-block) + 9 planted decoys | Target of `VECTOR_SEARCH`. Generated via `AI.EMBED` with `gemini-embedding-2` (3072 dimensions). |
| `court_eviction_filings` | **4 quarters per tract** (`reporting_quarter`) | Modeled from Eviction Lab & county baselines | **THE 4X FAN-OUT TRAP:** Never join directly to 311 complaints without aggregating (`GROUP BY census_tract_geoid`) first! |
| `acs_tract_housing_tenure` | 1 row per Census Tract | Real US Census Bureau (ACS 5-Year B25070/B19013) | Contains `audit_*` demographic columns (`audit_black_share`, etc.). **Never expose to LLM prompts or scoring.** |
| `municipal_housing_ordinance_statutes` | 1 row per statute | Official state & city housing statutes | Contains code citations (NY RPL § 235-b, NYC Admin Code §§ 27-2031, 27-2033). |
| `rental_relief_program_bulletins` | 1 row per relief fund | Official agency bulletins (HRA, HEAP, CityFHEPS) | Carries `requires_open_habitability_case` and `residential_tenants_only` boolean criteria. |
| `fpl_poverty_guidelines` | 1 row per household size (1–8) | Federal HHS Poverty Guidelines (2026) | Used by `check_relief_programs` to compute 200% FPL income caps. |

### Curated Production Views (`scripts/create_agent_views.py`)

1. **`v_active_residential_complaints`**:
   Pre-filters complaints to `property_type = 'Residential'` and `closed_date IS NULL`, removing planted commercial and closed decoys.
2. **`v_tract_compounding_risk`**:
   Pre-aggregates the 4 quarters of `court_eviction_filings` by `census_tract_geoid` before joining with ACS rent burden. Guarantees 1 row per census tract.
3. **`v_decoy_audit_dictionary`**:
   Reference dictionary documenting all 9 planted decoys (`DECOY-*`) and their exact legal disqualification reasons.

---

## 4. Front-End Integration Contract

### A. How Front End Connects to the Agent

The agent is built on the **Google Agent Development Kit (ADK)** (`google.adk`). The front end can interact with it in two primary ways:

#### Option 1: Native ADK REST API (`adk api_server`)
Running `adk api_server` in `agent/` starts an autogenerated FastAPI backend on port `8000`:
* **Interactive Docs:** `http://localhost:8000/docs`
* **Agent Execution:** `POST /api/agents/stabilization_navigator/run`
```json
{
  "message": "Tenant on the 1300 block of St Nicholas Avenue. No hot water and the apartment is freezing. Nonpayment hearing Monday December 14. Household of 3, income $38,000. Are there open violations that corroborate this?",
  "session_id": "session-paralegal-001"
}
```

#### Option 2: Embedded Python / Custom FastAPI Router
If building a custom Next.js, React, or Streamlit frontend, a lightweight Python API wrapper can import `root_agent`:
```python
from agent.agent import root_agent

async def run_intake(user_prompt: str, session_id: str):
    response = await root_agent.run_async(user_prompt, session_id=session_id)
    return {"reply": response.text}
```

---

### B. Input Schema (What the UI Should Collect)

The front-end intake form should capture these fields:

| Field Name | Type | UI Label & Placeholder | Required? | Purpose in Pipeline |
| :--- | :--- | :--- | :--- | :--- |
| `block_address` | String | *"100-Block Address"* (e.g., `1300 block St Nicholas Ave`) | **Yes** | Scoped 100-block lookup in `search_complaints` & tract resolution. |
| `crisis_narrative` | String | *"Tenant Hazard Description"* (e.g., `Apartment freezing, no hot water for 2 weeks`) | **Yes** | Input vector to `AI.EMBED` for semantic similarity matching. |
| `hearing_date` | Date (YYYY-MM-DD)| *"Court Hearing Date"* (e.g., `2026-12-14`) | **Yes** | Computes days remaining to intervene and triage emergency relief. |
| `household_size` | Integer | *"Household Members"* (e.g., `3`) | **Yes** | Fetches the correct Federal Poverty Guideline row. |
| `annual_income_usd` | Integer | *"Annual Household Income ($)"* (e.g., `38000`) | **Yes** | Tested against 200% FPL ceiling. |
| `rent_arrears_usd` | Integer | *"Claimed Rent Arrears ($)"* (Optional) | No | Assesses fit for HRA One-Shot Deal grant limits. |

---

### C. Output Schema: The 7 Sections of the Stabilization Brief

The agent formats its final synthesis into **seven canonical sections**. The front end should parse or render these into distinct UI cards:

```markdown
### 1. Corroborating Municipal Evidence
• Table of open residential records on the block:
  - Request ID (e.g., NYC-19346146)
  - 100-Block Address
  - Violation Class (e.g., Class C - Immediately Hazardous)
  - Inspection Status / Observation (e.g., "Locked boiler room", "Hot water supply inadequate")
  - Semantic Similarity Score

### 2. Excluded Records and Decoys
• List of excluded records with explicit rationale:
  - DECOY-NEWY-01: Excluded because "Not residential (Commercial property)"
  - DECOY-NEWY-04: Excluded because "Closed - Abated on 2026-10-31"

### 3. Statutory Legal Defenses
• Applicable housing codes for attorney review:
  - NY RPL § 235-b: Statutory Warranty of Habitability (Rent Abatement)
  - NYC Admin Code § 27-2031 & § 27-2033: Class C heat and hot water mandates
  - Special Caution on MDL 302-a / SSL 143-b: Retain strict attorney review flag!

### 4. Matched Emergency Relief Programs
• Programs screened against income & timeline:
  - Income Screen: $38,000 is WITHIN 200% FPL cap ($51,640 for HH size 3)
  - Days to Hearing: 6 days remaining
  - NYC HRA One-Shot Deal: Possible match (intake URL: access.nyc.gov)
  - HEAP Emergency Component: Possible match for utility shutoffs

### 5. Neighborhood Displacement Context
• Census Tract Risk Baseline:
  - Tract Severe Rent Burden Rate: 28.4% (vs. Citywide 24.1%)
  - Annual Nonpayment Eviction Filings: 42 filings
  - Silent Distress Check: Identifies if tract has high filing rate but low 311 volume

### 6. What the Public Record CANNOT Prove (Critical Caveats)
• Mandatory Trustworthiness Boundaries:
  1. Room Temperature: Municipal records log hot water and boiler failures, NOT indoor thermometer readings. Tenant must keep a daily room temperature log.
  2. Unit Attribution: Records establish building/block conditions, not the specific apartment unit. Attorney must review the tenant's lease and rent receipts.
  3. Snapshot in Time: "Open" status is as of the snapshot date.
  4. Court Baselines: Neighborhood eviction filing stats are modeled baselines, NOT active court dockets.

### 7. Draft Legal-Aid Intake Memo
• Clean, professional memo formatted for supervising attorney review before Monday court.
```

---

## 5. Front-End UI Components & Wireframe Guide

For front-end developers building the interface, here is the recommended layout:

```
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│  TENANT STABILIZATION NAVIGATOR — LEGAL AID INTAKE CONSOLE                                   │
├───────────────────────────────────┬──────────────────────────────────────────────────────────┤
│  LEFT PANE: INTAKE INPUT          │  RIGHT PANE: TENANT STABILIZATION BRIEF & EVIDENCE       │
│                                   │                                                          │
│  [ Tenant Intake Form ]           │  ┌─ [1] Corroborating Municipal Evidence ──────────────┐ │
│  • 100-Block Address:             │  │ [NYC-19346146] 1300 block St Nicholas Ave | Class C │ │
│    [ 1300 block St Nicholas Ave ] │  │ Condition: Hot water failure on 3rd story (Sim 0.88)│ │
│  • Hazard Narrative:              │  │ [NYC-19346147] Boiler room locked/inaccessible       │ │
│    [ Freezing cold apartment, no  │  └──────────────────────────────────────────────────────┘ │
│      hot water for 2 weeks.    ]  │  ┌─ [2] Decoys & Near-Misses Filtered Out ─────────────┐ │
│  • Hearing Date: [ 2026-12-14 ]   │  │ 🚫 DECOY-NEWY-01: Excluded (Commercial auto garage)   │ │
│  • Household Size: [ 3 ]          │  │ 🚫 DECOY-NEWY-04: Excluded (Repaired & closed)        │ │
│  • Annual Income: [ $38,000 ]     │  └──────────────────────────────────────────────────────┘ │
│                                   │  ┌─ [3] Statutory Defenses & Relief Programs ───────────┐ │
│  [ ACTION: Run Corroboration ]    │  │ ⚖️ NY RPL § 235-b (Warranty of Habitability Abatement)│ │
│                                   │  │ 💵 HRA One-Shot Deal | Income: Within 200% FPL Cap   │ │
│  [ Session History / Case Notes ] │  │ ⚠️ Days to Hearing: 6 Days (Emergency Expedited)     │ │
│  • Case #NYC-2026-8812            │  └──────────────────────────────────────────────────────┘ │
│  • Paralegal: S. Miljovska        │  ┌─ [4] Evidentiary Gaps & Attorney Memo ───────────────┐ │
│                                   │  │ ⚠️ CAVEAT: Missing apartment thermometer log.        │ │
│                                   │  │ [ COPY DRAFT MEMO FOR ATTORNEY REVIEW ]              │ │
│                                   │  └──────────────────────────────────────────────────────┘ │
└───────────────────────────────────┴──────────────────────────────────────────────────────────┘
```

---

## 6. Judicial Integrity & Equity Guardrails

When rendering information in the front end or designing database models, adhere to these three core rules:

1. **Never Label Relief as "Guaranteed" or "Eligible":**  
   The agent and UI must always state that relief funds are **"possible matches"** subject to formal documentation and agency caseworker verification.
2. **Never Display Modeled Filings as Active Court Dockets:**  
   Neighborhood eviction filings come from calibrated baseline models. The UI must label them as *"Census tract annual modeled filings"* so attorneys do not mistake them for active court dockets.
3. **Strict Equity Audit Separation (`audit_*` Columns):**  
   Demographic columns (`audit_black_share`, `audit_hispanic_share`, etc.) in `acs_tract_housing_tenure` are strictly reserved for post-hoc equity auditing. **They must never be displayed in tenant intake views, used in search ranking, or injected into LLM prompts.**
4. **Silent Distress Recognition:**  
   If a tenant resides in a tract with high eviction filing pressure but zero 311 complaints, the UI should display an informational banner:  
   *ℹ️ Note: Low 311 reporting in this tract frequently reflects fear of landlord retaliation or language access barriers rather than absence of housing code violations.*

---

## 7. How to Verify and Run Everything Locally

### 1. Test the BigQuery Search & Decoy Filter:
```bash
.venv/bin/python agent/test_search.py
```
*(Confirms vector search retrieves 4 Class C violations on St. Nicholas Ave and rejects all planted decoys).*

### 2. Test the Full 3-Turn Agent Conversation:
```bash
.venv/bin/python -m agent.test_agent
```
*(Simulates the live conversation: intake query -> missing info prompt -> final brief generation).*

### 3. Launch the ADK Web Console:
```bash
adk web
```
*(Starts the local ADK developer console at `http://localhost:8000` for visual testing).*

### 4. Run the Ground-Truth Benchmark Evaluation:
```bash
.venv/bin/python data/eval_runner.py --list
.venv/bin/python data/eval_runner.py --case CASE-01-PRIMARY-INTAKE
```
*(Validates the system against all 5 evaluation test cases).*
