# Pitch Deck: Affordable Housing Stability & Eviction Prevention Navigator
**Challenge 02:** Affordable Housing Stability (Agents for Impact 2026)  
**Team:** Team 107 (Table 7)  
**Track:** Track 1 — Today at Intake  
**Metro:** New York City  
**Target User:** Right-to-Counsel Legal-Aid Paralegal & Housing Counselor (Human-in-the-loop)

---

## Slide 1: Hook & Title
- **Headline:** Affordable Housing Stability & Eviction Prevention Navigator
- **Subheadline:** Connecting Municipal Building-Code Files to Housing Court Dockets Before Monday Morning
- **Team & Track:** Team 107 | Track 1: Today at Intake | Metro: New York City
- **The Core Mission:** Turning uncorroborated five-minute hallway settlements into statutory habitability defenses and emergency rental grants.
- **Speaker Note:**
  > *"Good afternoon. Today, Team 107 is presenting our Eviction Prevention Navigator for New York City. We bridge the gap between municipal building habitability records and emergency rental assistance before tenants face Monday morning court hearings."*

---

## Slide 2: The Monday Morning Crisis in New York City (The Problem)
- **The NYC Scale:**
  - **168 Census Tracts** & **437,111 renter households** (4× the density of other challenge metros).
  - **25.2% Severe Rent Burden:** Over 1 in 4 NYC families spend more than **50% of their paycheck on rent**.
  - **45,471 Annual Eviction Filings:** Nearly **7× Chicago** (6,563) and **19× San Francisco** (2,359).
- **The Triage Bottleneck:**
  - Families facing nonpayment eviction frequently live in buildings with active, severe code violations (no heat, sewage backups, hazardous wiring).
  - Legal-aid intake paralegals have only **10 to 15 minutes** per household.
  - Citizen descriptions never match legal statute citations, and municipal records are buried in thousands of noisy 311 complaints.
- **The Failure Mode:** Tenants sign away statutory defenses or lose by default in hallway settlements because nobody connected the city's building-code inspection file to the docket in time.
- **Speaker Note:**
  > *"In New York City, over 45,000 eviction filings hit housing courts every year, with one in four renters paying over half their income on rent. Most tenants hauled into court for nonpayment live in buildings with active code violations that legally entitle them to emergency grants and rent withholding defenses. But with only minutes per intake, paralegals cannot manually sift through thousands of 311 records before the hearing starts."*

---

## Slide 3: Our Solution & Track 1 Architecture
- **Persona:** Decision-support copilot for legal-aid staff (human reviews everything, not tenant-facing, not automated legal advice).
- **Input:** Everyday tenant intake narrative:  
  *“Radiators stone cold since Tuesday, water leaking into kitchen breaker box, nonpayment hearing Monday at 9am.”*
- **The Corroboration Engine:**
  1. **BigQuery Vector Search (`AI.EMBED` + `gemini-embedding-2`):** Matches citizen descriptions to municipal 311 narratives semantically.
  2. **Relational Post-Filter:** Enforces `property_type = 'Residential' AND closed_date IS NULL` to eliminate decoys.
  3. **Relief Gating (2× Funding Unlock):** NYC has 4 programs (2 general, 2 habitability-contingent). Finding an active habitability violation **doubles the relief programs** unlocked for the family.
  4. **Fan-Out-Safe Aggregation:** Pre-aggregates 4-quarter eviction filings before tract joins.
- **Output:** **The Tenant Stabilization Brief** (corroborated evidence, statute citation, relief grant link, tract context, evidentiary boundaries, and draft legal-aid memo).
- **Speaker Note:**
  > *"Our Track 1 Navigator takes an everyday crisis narrative, runs BigQuery Vector Search against 311 narratives, applies strict relational eligibility filters, and matches municipal housing statutes and relief funds. Corroborating an active code violation unlocks twice as many emergency relief funds for the tenant."*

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
     - *Our fix:* Semantic Vector Search + hard relational post-filter caught all 9 decoys.
  2. **The 4× Fan-Out Trap:** `court_eviction_filings` has 4 quarters per tract. A naive join inflates complaint counts 4×. We pre-aggregated all 4 quarters via a safe CTE.
  3. **Leading-Zero GEOID Preservation:** Preserved 11-character string GEOIDs throughout schemas, preventing silent join dropouts.
- **Speaker Note:**
  > *"Judges reward rigor. We explicitly distinguish real Census and 311 data from modeled quarterly court filings. Furthermore, we solved the 4x join inflation bug, preserved leading-zero tract IDs, and proved that vector search alone is vulnerable without our relational post-filter to catch planted commercial and closed decoys."*

---

## Slide 5: Live Demo — 1300 Block of St Nicholas Ave
- **The Household:** Single mother with a Monday nonpayment hearing; freezing unit and locked boiler room.
- **What Our Agent Corroborates on That Block:**
  - `NYC-19346146` & `NYC-19346149`: Class C violations for hot water outages (units on 3rd & 4th floors).
  - `NYC-19346147`: Heating system inaccessible, boiler room locked.
  - `NYC-19346148`: Self-closing fire doors missing/defective.
- **What Our Agent Explicitly Refuses to Overstate (Honest Evidentiary Boundaries):**
  - **No record says "no heat":** It corroborates *hot water outages and locked boiler*, but explicitly warns the attorney that no inspector cited "no heat".
  - **Block vs. Unit:** It corroborates 100-block building conditions, not the tenant's individual apartment number.
  - **Snapshot Date:** Confirms records are active as of the municipal snapshot.
- **Matched Action:** Cites NYC Housing Maintenance Code § 27-2029 (heat/hot water duty), unlocks habitability defense grant, and drafts the supervisor memo.
- **Speaker Note:**
  > *"In our live demo on the 1300 block of St. Nicholas Avenue, our agent corroborates four open Class C violations. Crucially, it displays honest evidentiary boundaries: it explicitly notes that while hot water outages and a locked boiler room are proven, no city record specifically says 'no heat'—arming the attorney with defensible facts, not AI hallucinations."*

---

## Slide 6: Post-Output Equity Audit & "Silent Distress"
- **Responsible AI Rule:** Demographic columns (`audit_*`) are **strictly excluded** from prompts, vector embeddings, and ranking algorithms.
- **The Empirical Finding:** 311 complaint volume is **not** ground truth. In high-rent-burden tracts, low-income and immigrant tenants frequently do not call 311 due to fear of landlord retaliation, lease termination, or immigration scrutiny.
- **Silent Distress Tracts:** We identified high-eviction, high-rent-burden tracts in NYC that carry **$\le 1$ open 311 complaint**.
- **Actionable Equity Policy:** Our agent flags silent distress zones so legal aid can:
  1. Route tenants to funds where `requires_open_habitability_case = FALSE`.
  2. Deploy proactive mobile intake and bilingual clinic door-knocking before Monday filings occur.
- **Speaker Note:**
  > *"We kept demographic audit columns strictly out of our model inputs. In our post-output Equity Audit, we discovered 'silent distress' tracts—areas with extreme rent burden and eviction spikes but almost zero 311 calls because tenants fear retaliation. Our navigator surfaces these tracts so clinics can proactively provide relief even when city inspection tickets are missing."*

---

## Slide 7: Tech Stack, Live Deployment & Future Range
- **Core Stack:**
  - **Framework:** Python ADK (Agent Development Kit) & Gemini.
  - **Database & Search:** BigQuery `AI.EMBED` + `VECTOR_SEARCH` (`gemini-embedding-2`).
  - **Integration:** BigQuery MCP Server + Custom Corroboration & Filtering Tool.
  - **Hosting:** Live on Google Cloud (Cloud Run).
- **Future Range (+10 Bonus Points):**
  - Pre-hearing urgency weighting (72-hour vs. 30-day hearing triage).
  - Automated 311 intake drafter for tenants living in uninspected units to initiate city inspection records safely.
- **Submission Artifacts Ready:** Public GitHub Repo, Cloud Run Endpoint, Pitch Deck, 3-Minute Video.
- **Speaker Note:**
  > *"Built with Python ADK, Gemini, BigQuery Vector Search, and MCP, our agent is live on Cloud Run. It transforms complex municipal records into actionable justice under the clock. Thank you."*
