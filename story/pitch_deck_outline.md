# Pitch Deck Outline — Team 107
**Challenge 02:** Affordable Housing Stability & Eviction Prevention Navigator  
**Track 1:** Today at Intake  
**Metro:** New York City  

---

### Slide 1: Title & Hook
- **Title:** Affordable Housing Stability & Eviction Prevention Navigator
- **Subtitle:** Connecting Municipal Building Records to Housing Court Dockets Before Monday Morning
- **Team:** Team 107 (Table 7)
- **Tagline:** Turning uncorroborated hallway settlements into defensible habitability defenses and emergency relief grants.

---

### Slide 2: The Monday Morning Crisis (Problem Statement)
- **The Human Reality:** Over 25% of New York City renter households face severe rent burden (spending over 50% of income on rent).
- **The Hallway Tragedy:** Families summoned to housing court for nonpayment often live in buildings with documented, active Class C violations (no heat, collapsed ceilings, toxic mold).
- **The Bottleneck:** Legal-aid paralegals have 10-15 minutes per intake. Citizen descriptions never match legal statutes, and municipal records are buried in thousands of noisy 311 logs.
- **The Result:** Tenants lose by default or sign bad hallway settlements because nobody connected the city's building-code file to the docket in time.

---

### Slide 3: Our Solution & Track 1 Architecture
- **Persona:** Decision-support assistant for Right-to-Counsel Legal-Aid Paralegals (Human-in-the-loop).
- **Input:** Tenant intake narrative in plain language (*"No hot water, freezing apartment, nonpayment hearing Monday at 9am"*).
- **Output:** **Tenant Stabilization Brief** — Corroborated 100-block records, matching housing statute, eligible emergency relief fund, and drafted attorney intake memo.
- **Architecture Diagram:**
  - Tenant Intake Query -> BigQuery `AI.EMBED` + `VECTOR_SEARCH` (`gemini-embedding-2`)
  - Relational Post-Filter (Hard exclusion of commercial/closed decoys)
  - Pre-aggregated Tract Eviction & ACS Rent Burden Join
  - Gemini Synthesis -> Defensible Tenant Stabilization Brief

---

### Slide 4: Technical Rigor & Traps Avoided (Judging: Rigor & Judgment - 25%)
- **Data Provenance Honesty:**
  - Real: US Census ACS 5-Year tenure data & NYC 100-block 311 housing narratives.
  - Modeled: Quarterly eviction filings (calibrated to county court baselines due to Eviction Lab's lack of tract-level NYC coverage).
  - Planted: 9 `DECOY-*` test cases specifically engineered to test filter rigor.
- **3 Traps We Solved:**
  1. **4x Join Inflation:** Pre-aggregated all 4 quarters of eviction filings before joins.
  2. **Decoy Rejection:** Semantic search matches decoy heat/mold text; our relational post-filter caught and explained all 9 decoys.
  3. **GEOID Integrity:** Strict string treatment preserved all 11-digit leading-zero census tract joins.

---

### Slide 5: Live Demo Scenario — 1300 Block of St Nicholas Ave
- **The Tenant:** Single mother facing nonpayment hearing Monday, Dec 14; boiler is locked, apartment freezing, no hot water.
- **What Our Agent Corroborated:**
  - `NYC-19346146` & `NYC-19346149`: Open Class C violations for hot water outages.
  - `NYC-19346147`: Heating system inaccessible, boiler room locked.
  - `NYC-19346148`: Self-closing fire doors defective.
- **What Our Agent Refused to Overstate (Honest Boundaries):**
  - Clarified that records corroborate *no hot water and locked boiler*, but **no record explicitly says "no heat"**.
  - Clarified that 100-block data corroborates building/block conditions, not the specific unit.

---

### Slide 6: Post-Output Equity Audit
- **Methodology:** Race/ethnicity (`audit_*`) strictly excluded from search, ranking, and prompts. Used exclusively for post-output equity evaluation.
- **Key Finding:** Low-income tracts with highest severe rent burden often experience 311 under-reporting due to fear of landlord retaliation or language barriers.
- **Actionable Insight:** Our agent flags "silent distress" tracts so legal-aid clinics can proactively provide relief routing even when active 311 records are sparse.

---

### Slide 7: Tech Stack, Deployment & Future Impact
- **Stack:** Python ADK (Agent Development Kit), Gemini, BigQuery Vector Search, BigQuery MCP Server, Custom Corroboration Tool, Cloud Run.
- **Deployment:** Live on Google Cloud (Cloud Run).
- **Future Range:** Automated 311 inspection filing assistant for tenants without prior city complaints, plus pre-hearing deadline urgency weighting.
