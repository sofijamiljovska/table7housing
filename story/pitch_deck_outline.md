# Pitch Deck: Affordable Housing Stability & Eviction Prevention Navigator
**Challenge 02:** Affordable Housing Stability (Agents for Impact 2026)  
**Team:** Team 107 (Table 7)  
**Track:** Track 1 — Today at Intake  
**Metro:** New York City  
**Target User:** Right-to-Counsel Legal-Aid Paralegal & Housing Counselor (Human-in-the-loop)

---

## Slide 1: Hook & Title
- **Headline:** Affordable Housing Stability & Eviction Prevention Navigator
- **Subheadline:** Connecting Municipal Building-Code Files to Housing Court Intake Before Monday Morning
- **Team & Track:** Team 107 | Track 1: Today at Intake | Metro: New York City
- **The Core Mission:** Finding the evidence, possible defenses and relief options before a rushed hallway settlement.
- **Speaker Note:**
  > *"Good afternoon. Today, Team 107 is presenting our Eviction Prevention Navigator for New York City. We bridge the gap between municipal building habitability records and emergency rental assistance before tenants face Monday morning court hearings."*

---

## Slide 2: The Monday Morning Crisis in New York City (The Problem)
- **The NYC Scale:**
  - **168 census tracts** in our dataset, with **437,111 renter-occupied units** (4× the tracts of other challenge metros).
  - **25.2% severe rent burden:** about 1 in 4 renter households spend more than **50% of income on rent** (US Census ACS).
  - **45,471 annual eviction filings (MODELED, not court records)** across those 168 tracts.
- **The Triage Bottleneck:**
  - Families facing nonpayment eviction often live in buildings with code violations (no heat, sewage backups, hazardous wiring).
  - Legal-aid intake paralegals have only minutes per household.
  - Everyday descriptions rarely match the wording inspectors use.
- **The Failure Mode:** Tenants sign away statutory defenses or lose by default in hallway settlements because nobody connected the city's building-code inspection file to the docket in time.
- **Speaker Note:**
  > *"In the New York neighborhoods in our data, about one in four renters pays over half their income on rent, and our modeled estimate is over 45,000 eviction filings a year. City violation records can support a tenant's case, but with only minutes per intake, someone has to find them before the hearing."*

---

## Slide 3: Our Solution & Track 1 Architecture
- **Persona:** Decision-support copilot for legal-aid staff (human reviews everything, not tenant-facing, not automated legal advice).
- **Input:** Everyday tenant intake narrative:  
  *“Radiators stone cold since Tuesday, water leaking into kitchen breaker box, nonpayment hearing Monday at 9am.”*
- **The Corroboration Engine:**
  1. **BigQuery Vector Search (`AI.EMBED` + `gemini-embedding-2`):** Matches citizen descriptions to municipal 311 narratives semantically.
  2. **Relational Post-Filter:** Enforces `property_type = 'Residential' AND closed_date IS NULL` to eliminate decoys.
  3. **Relief Screening:** NYC has 4 programs in our data; 2 require an open habitability case. The agent marks each "possible" and lists what staff must still confirm. It never decides eligibility.
  4. **Fan-Out-Safe Aggregation:** Pre-aggregates 4-quarter eviction filings before tract joins.
- **Output:** **The Tenant Stabilization Brief** (block-level evidence, excluded records, statutes, relief screening, tract context, evidentiary limits, and a draft intake memo).
- **Speaker Note:**
  > *"Our Navigator takes an everyday description, searches city violation records by meaning, applies strict residential and open-case rules, and screens statutes and relief programs for a person to check."*

---

## Slide 4: Technical Rigor & Traps Avoided (Judging: Rigor & Judgment - 25%)
- **Data Provenance Honesty:**
  - **Real Public Data:** US Census ACS 5-Year housing tenure (`acs_tract_housing_tenure`) & municipal 100-block 311 narratives (`municipal_311_housing_complaints`).
  - **Modeled Data:** Quarterly eviction filings (`court_eviction_filings`), explicitly modeled because Eviction Lab lacks tract-level NYC coverage. *Never presented as personal court dockets.*
  - **Planted Traps:** 9 `DECOY-*` test cases per metro.
- **3 Traps We Engineered Defenses Against:**
  1. **Why Naive Keyword Search (`LIKE '%no heat%'`) Fails:**
     - Misses real emergencies: citizen phrasing like *"radiators stone cold"* or *"boiler shutdown"*.
     - Pulls in decoys: commercial warehouses (*"commercial warehouse heater off"*) and closed repairs (*"mold remediation completed - abated"*).
     - *Our fix:* Semantic vector search + hard relational post-filter. In our tests a planted decoy ranked **#1 of 174** for all four searches, and the filter excluded all 9 every time.
  2. **The 4× Fan-Out Trap:** `court_eviction_filings` has 4 quarters per tract. A naive join inflates complaint counts 4×. We pre-aggregated all 4 quarters via a safe CTE.
  3. **Leading-Zero GEOID Preservation:** Preserved 11-character string GEOIDs throughout schemas, preventing silent join dropouts.
- **Speaker Note:**
  > *"Judges reward rigor. We explicitly distinguish real Census and 311 data from modeled quarterly court filings. Furthermore, we solved the 4x join inflation bug, preserved leading-zero tract IDs, and proved that vector search alone is vulnerable without our relational post-filter to catch planted commercial and closed decoys."*

---

## Slide 5: The 20-Minute Paralegal Dialogue (7 Questions That Win or Lose a Case)
- **The Context:** A legal-aid intake paralegal has 20 minutes before a Monday morning nonpayment hearing.
- **The Dialogue Matrix (What They Ask ➔ What Answers It):**

| What the Paralegal Asks | What Answers It | Underlying Engine / Rigor |
|---|---|---|
| *"Are there open residential habitability complaints near this block matching heat loss or electrical water intrusion?"* | **`search_complaints` tool** | BigQuery `AI.EMBED` + `VECTOR_SEARCH` (`gemini-embedding-2`) filtered to `property_type = 'Residential'` & `closed_date IS NULL` |
| *"Why did you exclude that severe boiler shutdown complaint on the next block?"* | **Decoy Explainer (`classify`)** | Explains exclusion reasons (`Not residential` or `Closed - Abated`) & catches all 9 planted `DECOY-*` traps |
| *"Which local statute covers withholding rent or habitability defense for heat and electrical hazards?"* | **`get_statutes` tool** | Matches NYC statutes (NY RPL § 235-b, NYC Admin Code § 27-2005) & attaches mandatory cautions (MDL § 302-a) |
| *"Which emergency stabilization fund still fits this household, and does it require an open habitability case?"* | **`check_relief_programs` tool** | Screens against 200% Federal Poverty Level ($54,640 for 3) & weights HRA One-Shot Deal for imminent hearings |
| *"How severe is eviction filing pressure and rent burden in this census tract compared with the rest of the metro?"* | **`get_neighborhood_context` tool** | Joins real Census ACS tenure to pre-aggregated court eviction filings via a safe CTE (avoiding 4× fan-out) |
| *"Who lives in the tracts our triage rules prioritize, and where might 311 under-reporting blind us?"* | **Post-Output Equity Audit** | Evaluates 32 "Silent Distress" tracts (37.9% severe rent burden, 0 311s) while keeping demographics out of prompts |
| *"Help a tenant document a brand-new hazard not yet reported to 311"* | **`draft_311_inspection_request` tool** | Proactive intake: translates new hazards into Class C municipal code packets, evidence checklist & zero-record relief routing |
| *"Draft the intake corroboration memo and relief referral packet so the attorney can review it tonight."* | **Gemini Synthesis** | Generates the 7-part **Tenant Stabilization Brief** with cited request IDs, statute citations, and evidentiary limits |

- **Grounding Case (1300 Block of St Nicholas Ave):**
  - **Corroborated:** 4 open Class C violations (`NYC-19346146`, `NYC-19346147`, etc. for hot water & locked boiler room).
  - **Honest Evidentiary Limits:** Agent explicitly notes that no city violation says "no heat", that block records corroborate street infrastructure rather than individual apartments, and requires room temperature logs.
- **Speaker Note:**
  > *"Rather than a brittle one-shot prompt, our system acts as a true conversational copilot across a 20-minute intake. In seven quick questions, the paralegal searches municipal records semantically, investigates excluded decoys, identifies statutory habitability defenses, screens emergency cash assistance, assesses census tract displacement risk, audits for under-reporting bias, and drafts an attorney-ready memo with honest evidentiary boundaries."*

---

## Slide 6: Post-Output Equity Audit & "Silent Distress"
- **Responsible AI Rule:** Demographic columns (`audit_*`) are **strictly excluded** from prompts, vector embeddings, and ranking algorithms.
- **The Audit Numbers** (32 tracts with severe rent burden of 30%+, 5+ modeled nonpayment filings per 100 renter units, and **no** open record in our data, vs. all 168 tracts):
  - Severe rent burden: **37.9%** vs. 25.2%. Modeled nonpayment filings per 100 renter units: **12.7** vs. 8.7. Renter units: 73,682.
  - Hispanic share **45.6%** vs. 36.3%; Asian **19.1%** vs. 12.4%; Black 21.3% vs. 21.2%; white **12.0%** vs. 27.2% (renter-weighted).
  - Only **38 of 168** tracts have any open record in our data.
- **What This Does Not Show:** Our 165 New York records span only October 31 to November 1, 2026, so a missing record is not proof of under-reporting. It does show that requiring an open record would leave out high-need tracts.
- **Possible Explanation (a hypothesis, not tested):** tenants may avoid reporting because of retaliation fears or language barriers.
- **What Legal Aid Could Do** (a proposal; the agent does not flag these tracts today):
  1. Route tenants to funds where `requires_open_habitability_case = FALSE`.
  2. Deploy proactive mobile intake and bilingual clinic door-knocking before Monday filings occur.
- **Speaker Note:**
  > *"Demographic columns never reach the model. In a separate audit we found 32 high-need tracts with no open record in our data, with a higher Hispanic and Asian share than the city overall. Our records cover only two days, so we don't claim to know why. We do know that waiting for a record would miss these neighborhoods."*

---

## Slide 7: Tech Stack, Live Deployment & Future Range
- **Core Stack:**
  - **Framework:** Python ADK (Agent Development Kit) & Gemini.
  - **Database & Search:** BigQuery `AI.EMBED` + `VECTOR_SEARCH` (`gemini-embedding-2`).
  - **Integration:** BigQuery MCP Server (table metadata only, by design) + our own search, statute, relief and neighborhood tools.
  - **Hosting:** Live on Google Cloud (Cloud Run).
- **Production Capabilities Beyond the Starter Baseline (+10 Bonus Points):**
  - **Pre-hearing urgency weighting:** Implemented in `check_relief_programs` (72-hour emergency stay & cash grants vs. 30-day substantive habitability defense triage).
  - **Proactive 311 Intake Drafter:** Implemented in `draft_311_inspection_request` to overcome zero-record under-reporting on uninspected blocks.
- **Future Vision (Next Steps):**
  - Transit routing integration for courthouse arrival before 9am docket call.
  - Multi-paralegal transactional task locking on Cloud SQL / Firestore.
- **Speaker Note:**
  > *"Built with Python ADK, Gemini, BigQuery Vector Search and MCP, our agent is live on Cloud Run. It helps staff walk in with facts, and says plainly what the facts can't prove. Thank you."*
