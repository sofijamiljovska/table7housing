# Judges' Playbook: Rigor & Judgment (25% Score Guide)

**Challenge 02:** Affordable Housing Stability (`A4I2026-challenge-housing`)  
**Team:** Team 107 (Table 7) · **Track:** Track 1 (Today at Intake) · **Metro:** New York City  

---

## Executive Summary: How to Stand Out & Win This 25%

The **Rigor & Judgment** category (25% of your total score) is where teams typically lose or win the hackathon. Most submissions build a working LLM agent, but fail because they:
1. Treat modeled or synthetic test data as live court records.
2. Leak demographic variables into prompt scoring or embeddings.
3. Fall for the 4× quarterly join explosion bug or miss the 9 planted eligibility traps (`DECOY-*`).
4. Overclaim what public 311 records can legally prove in court.

This guide provides the exact **talking points, data metrics, slide placements, and Q&A answers** to prove deep methodological rigor to the judges.

---

## Quick Reference: The 4 Must-Show Proof Points

```
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│  1. DATA PROVENANCE HONESTY                                                                    │
│     • ACS Housing Tenure & 100-Block 311 = Real Public Records                                 │
│     • court_eviction_filings = Modeled (Eviction Lab lacks CA & tract-level NYC coverage)      │
│     • DECOY-* (9 per metro) = Planted eligibility traps (3 commercial, 3 abated, 3 no-viol)   │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│  2. VALIDATION & TRAPS AVOIDED                                                                 │
│     • Section 12 check log: 26/26 PASS, 0 FAIL                                                 │
│     • 11-char string GEOIDs: Preserves leading zero ('36061...' for NY)                        │
│     • Fan-out-safe CTE: Aggregates Q1–Q4 before joins, avoiding 4× complaint inflation         │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│  3. BIAS & UNDER-REPORTING HANDLING                                                            │
│     • Zero audit_* columns in prompts, embeddings, or ranking tools                            │
│     • Section 11 Equity Audit: 32 "Silent Distress" tracts in NYC (37.9% severe burden, 0 311) │
│     • Demographics: Silent tracts are 45.6% Hispanic (vs 36.3%) & 19.1% Asian (vs 12.4%)       │
├────────────────────────────────────────────────────────────────────────────────────────────────┤
│  4. EVIDENTIARY BOUNDARIES                                                                     │
│     • 100-block records corroborate block conditions, NOT an individual apartment or lease     │
│     • In demo: Records corroborate hot water outages & locked boiler, but NO record says       │
│       "no heat" (the agent explicitly highlights this gap)                                     │
│     • Agent outputs dedicated "Evidentiary Limits" block in the intake brief                   │
└────────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 1. Data Decisions You Can Defend (Real vs. Modeled vs. Planted)

### Where to Show It
- **Slide Deck (Slide 4):** A dedicated 3-row Data Provenance table.
- **Pitch Video (~1:00 mark):** A concise 10-second spoken clarification during the architecture explanation.

### Key Data Provenance Table

| Dataset | BigQuery Table | Real / Modeled / Planted | What to Say to Judges |
|---|---|---|---|
| **Census Housing Tenure** | `acs_tract_housing_tenure` | **Real Public Record** | US Census Bureau ACS 5-Year estimates (`B25070` rent burden & `B19013` median income). Contains real demographic audit shares. |
| **Municipal 311 Complaints** | `municipal_311_housing_complaints` | **Real Public Record** | 165 real NYC HPD violations (dated Oct 31–Nov 1, 2026), coarsened to 100-block level and pre-scrubbed for citizen PII. |
| **Quarterly Eviction Filings** | `court_eviction_filings` | **Modeled Data** | **State openly:** Modeled from county court baselines and ACS tenure because Princeton's Eviction Lab lacks California and tract-level NYC coverage. *Never present as live court dockets.* |
| **Planted Decoy Traps** | `DECOY-*` in complaints table | **Planted Traps (Synthetic)** | 9 labeled `[Planted Case]` rows per metro designed to trick naive vector search. |

### The 9 Planted Decoys (`DECOY-*`)
Naive semantic search ranks these high because their text describes emergencies ("no heat", "black mold"). Our **relational post-filter** catches them all:
- **3 Commercial Properties** (e.g., auto body shop, commercial warehouse heater off with zero residential tenants).
- **3 Closed - Abated** (landlord already remediated the defect; no longer active).
- **3 Closed - No Violation** (city inspection verified zero habitability defects).

---

## 2. Validation Checks, GEOIDs & The 4× Join Inflation Trap

### Where to Show It
- **Slide Deck (Slide 4) & Video:** Show a screenshot/inset of the Section 12 terminal output and the SQL CTE.
- **Codebase Artifact:** Run Section 12 in `notebooks/c_housing_01_load_explore.ipynb` to verify all 26 checks pass.

### Technical Defenses
1. **Automated Section 12 Validation:**
   - Evaluates directly against BigQuery tables, not in-memory DataFrames:
   - Output: `Validation summary: 26 checks — 26 PASS, 0 WARN, 0 FAIL`.
   - Confirms zero PII leaks (names, plates, apartment numbers completely redacted) and 100% foreign-key match between 311 complaints and census tracts.
2. **Preserving 11-Character Leading-Zero GEOIDs:**
   - In New York, the State FIPS code is `36`. If `census_tract_geoid` is converted to an integer, leading zeros are dropped, silently breaking all relational and spatial joins.
   - *Our Defense:* Enforce `census_tract_geoid` as a strict 11-character `STRING` across all schemas, Python models, and SQL queries.
3. **Avoiding the 4× Quarterly Join Inflation:**
   - *The Trap:* `court_eviction_filings` contains 4 quarterly rows per tract (`2025-Q3`, `2025-Q4`, `2026-Q1`, `2026-Q2`). Joining this table directly to 311 complaints or tracts multiplies complaint counts by **4×**.
   - *Our Defense:* Use a fan-out-safe Common Table Expression (CTE) pre-aggregating quarterly filings by `census_tract_geoid` before any join:
     ```sql
     WITH annual_filings AS (
         SELECT 
             census_tract_geoid,
             SUM(nonpayment_filings_count + holdover_or_no_fault_filings_count) AS annual_filings_total
         FROM court_eviction_filings
         GROUP BY census_tract_geoid
     )
     ```

---

## 3. Bias & Under-Reporting Handling (Equity Audit with Real Numbers)

### Where to Show It
- **Slide Deck (Slide 6 - Dedicated Slide):** Side-by-side metric cards comparing all NYC tracts to the "Silent Distress" tracts.
- **Agent Code:** Show that `audit_*` columns are strictly excluded from tool schemas, embeddings, and prompt templates.

### The Responsible AI Wall
- Columns `audit_black_share`, `audit_hispanic_share`, `audit_asian_share`, `audit_indigenous_share`, and `audit_white_share` are **never** passed into `gemini-embedding-2`, ranking formulas, or triage prompts.
- They are reserved strictly for the post-output **Equity Audit (Section 11)**.

### The NYC Section 11 Equity Audit Numbers

| Metric | All 168 NYC Tracts | 32 "Silent Distress" Tracts | Why This Matters to Judges |
|---|---:|---:|---|
| **Severe Rent Burden (50%+ income)** | 25.2% | **37.9%** | Severe rent distress is **+12.7 points higher** |
| **Modeled Evictions / 100 Renters** | 8.7 | **12.7** | Eviction pressure is **46% higher** |
| **Open 311 Records in Snapshot** | 165 total | **0 records** | Completely invisible in 311 logs |
| **Hispanic Population Share** | 36.3% | **45.6%** | High immigrant / ESL demographic concentration |
| **Asian Population Share** | 12.4% | **19.1%** | Significant non-English language presence |
| **White Population Share** | 27.2% | **12.0%** | Under-represented in silent distress tracts |

### Crucial Scientific Nuance (Say This Out Loud)
> *"Our 311 snapshot covers only two days (October 31 to November 1, 2026), so a lack of records in these tracts is not mathematical proof of permanent under-reporting. However, it proves that any triage system requiring an active 311 complaint as a gatekeeper would systematically disenfranchise immigrant and low-income tenants who fear landlord retaliation or face language barriers."*

**Actionable Mitigation:**
1. Direct silent-tract tenants to emergency funds where `requires_open_habitability_case = FALSE`.
2. Recommend mobile, bilingual legal clinics and physical door-to-door outreach.
3. **Proactive 311 Code Enforcement Intake (`draft_311_inspection_request`):** Rather than abandoning tenants on uninspected blocks, actively translate their plain-English crisis into an actionable Class C municipal inspection filing and evidence-gathering protocol.

---

## 3B. Beyond the Starter Baseline: Proactive 311 Intake Drafter

### What Sets Our Team Apart
The hackathon runbook explicitly identified this under *"The add-on we'd build if we had another four hours"* and *"Questions that need more than we gave you"*:
> *"Help a tenant document a brand-new hazard not yet reported to 311: A structured 311 intake drafter."*

**We didn't leave it as a hypothetical bullet point—we implemented and verified it.**

### What It Does in the Engine
When a tenant resides in a "Silent Distress" tract or on an uninspected block where `search_complaints` returns zero open matches:
1. **Official Municipal Hazard Classification:** Maps symptoms to exact NYC statutory codes (e.g. heating deficiency <68°F → **Class C Immediately Hazardous** under NYC Admin Code § 27-2029; hot water <120°F → § 27-2031; mold → Local Law 55 § 27-2017.4).
2. **Ready-to-File 311 Dispatch Script:** Assembles an official inspector dispatch script ready for 311 web portal or verbal intake phone calls.
3. **Tenant Evidence-Gathering Checklist:** Provides a courtroom-admissible evidence protocol (daily 3x room thermometer logs with clock photo, timestamped walkthrough video, written notice archive to landlord).
4. **Immediate Zero-Record Relief Routing:** Automatically highlights relief funds where `requires_open_habitability_case = False` (HRA One-Shot Deal, HEAP Emergency Cash) so families do not wait for bureaucratic inspection cycles to stop eviction.

### Verification & Automated Benchmark
- **Unit Test Suite:** `agent/test_311_drafter.py` (passes 100%).
- **Benchmark Evaluation:** `data/golden_eval_benchmark.json` Case `CASE-06-UNREPORTED-HAZARD-311-DRAFTER`.
- **Automated Runner:** `.venv/bin/python -m scripts.test_311_eval` evaluates all 9 legal and technical criteria with 100% pass rate.

---

## 4. Knowing What Your System Cannot Prove (Evidentiary Boundaries)

### Where to Show It
- **Agent Output (The Brief):** A prominent callout box in the Tenant Stabilization Brief.
- **Live Demo Video:** Highlight the boundary section as a core safety feature.

### St. Nicholas Avenue Scenario (Demo Case)
In our intake demo (1300 block of St. Nicholas Ave, nonpayment hearing Dec 14):
1. **What the record proves on that block:**
   - `NYC-19346146` & `NYC-19346149`: Class C violations for hot water outages (3rd and 4th floors).
   - `NYC-19346147`: Heating system inaccessible, boiler room locked.
   - `NYC-19346148`: Defective self-closing fire doors.
2. **What the agent explicitly refuses to claim:**
   - **No Record of "No Heat":** The tenant complained of a freezing apartment and broken heat. The agent explicitly reports: *"Records corroborate hot water outages and locked boiler room access, but no city violation specifically cites 'no heat'."*
   - **Block vs. Apartment Unit:** 100-block records corroborate street/block conditions, **not** conditions inside the tenant's individual apartment or building.
   - **Temporal Scope:** Violations represent a late-2026 municipal snapshot. Continued active failure must be verified via tenant testimony and on-site inspection.

---

## 5. Live Q&A Defense Script: Answers to Judges' Curveball Questions

### Q1: "Can an attorney present these 311 records in court as direct proof that this tenant had no heat?"
> **Winning Answer:**  
> *"No, and our agent states that in bold on the intake memo. A 100-block 311 record corroborates block-level infrastructure patterns—like locked boiler rooms or building-wide hot water outages—not the tenant's individual apartment. It gives the legal-aid paralegal corroborating context to request an adjournment or a court-ordered HPD inspection, never standalone proof."*

### Q2: "Did you feed demographic data into Gemini or your scoring algorithm to help disadvantaged neighborhoods?"
> **Winning Answer:**  
> *"Absolutely not. That would violate responsible AI principles and fair housing standards. The `audit_*` columns are strictly sequestered from all vector embeddings, prompts, and ranking queries. They are used exclusively in our Section 11 post-output Equity Audit to inspect whether our recommendations leave behind 'silent distress' communities."*

### Q3: "Why didn't you just use standard SQL `LIKE '%no heat%'` instead of BigQuery Vector Search?"
> **Winning Answer:**  
> *"Keyword search fails in both directions. It misses genuine emergencies where citizens write 'radiators stone cold' or 'boiler shutdown', while falsely retrieving commercial warehouses and closed repairs. BigQuery `AI.EMBED` captures semantic meaning, and our relational post-filter (`property_type = 'Residential' AND closed_date IS NULL`) eliminates all 9 planted decoys every time."*

### Q4: "Where did you get your court eviction filings data?"
> **Winning Answer:**  
> *"It is modeled. While Census ACS and municipal 311 complaints are real public data, eviction filings are modeled from county baselines and ACS tenure because Eviction Lab lacks California and tract-level NYC coverage. We state this transparently so attorneys never mistake them for live court dockets."*
