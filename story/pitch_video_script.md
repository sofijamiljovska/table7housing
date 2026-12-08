# Pitch Video Script (3-Minute Live Screen Walkthrough)
**Challenge 02:** Affordable Housing Stability (Agents for Impact 2026)  
**Team:** Team 107 (Table 7) | **Track:** Track 1 (Today at Intake) | **Metro:** New York City  
**Target Duration:** Exactly 2:50 - 2:58 (Strict 3:00 hard cutoff)  
**Presenter:** Story Lead  

---

### [0:00 - 0:35] Hook & Problem: The Monday Morning Crisis
**Visual:** Slide 1 / Slide 2 or intake triage dashboard showing NYC crisis numbers.

**Speaker (Clear, urgent tone):**
> *"In housing court, families can lose their homes in rushed hallway settlements, even when their buildings have serious hazards like no heat, sewage backups or leaking ceilings.
> In the New York neighborhoods in our data, about one in four renters spends over half their income on rent, and our modeled estimate is over 45,000 eviction filings a year.
> Habitability violations can support legal defenses and some relief programs. But paralegals have only minutes per family, and everyday descriptions rarely match inspectors' wording.
> For Team 107, we built the Affordable Housing Stability & Eviction Prevention Navigator—an intake decision-support copilot designed specifically for legal-aid staff to connect city building records to a tenant's intake before Monday morning."*

---

### [0:35 - 1:15] Technical Architecture & Rigor: Why Vector Search + Filtering Wins
**Visual:** Architecture diagram or BigQuery query showing `VECTOR_SEARCH` and the relational filter.

**Speaker:**
> *"Our system runs on Google's Agent Development Kit and Gemini, deployed on Cloud Run, with BigQuery Vector Search and Google's BigQuery MCP server.
> Here is why custom engineering was essential: if you use naive keyword searches like `LIKE '%no heat%'`, you fail in both directions. You miss real emergencies phrased as 'radiators stone cold' or 'boiler shutdown', while accidentally pulling in planted decoy cases like commercial warehouses or closed repairs.
> We built a tool that searches violation records by meaning using `gemini-embedding-2` in BigQuery, then applies a strict filter: residential and still open. In our tests a planted decoy ranked first every time, and the filter caught all nine.
> Furthermore, we prevented data inflation by pre-aggregating quarterly eviction filings before joining to census tracts, solving the four-times fan-out trap."*

---

### [1:15 - 2:15] Live End-to-End Walkthrough: 1300 Block of St Nicholas Ave
**Visual:** Screen-share of the live deployed chat/intake interface. Presenter pastes the scenario.

**Action:** Paste into agent:
> *"Tenant on the 1300 block of St Nicholas Avenue. No hot water and the apartment is freezing. Nonpayment hearing Monday December 14. Household of 3, income $38,000. Are there open violations that corroborate this?"*

**Then paste:** *"Why did you leave out other alarming records?"* and then *"Draft the brief."*

**Recording note:** the first answer took about 15 seconds and the brief about 35. Trim the waiting and show an on-screen note that it was trimmed.

**Speaker:**
> *"Here is our deployed agent. A paralegal describes a made-up household on the 1300 block of St Nicholas Avenue with a Monday nonpayment hearing.
> It finds the evidence and drafts the Tenant Stabilization Brief:
> First, four open Class C violations on that block: two for hot water, a locked boiler room, and defective self-closing doors.
> Second, it says what the record can't prove: no record says 'no heat', and a violation on the block may not be in this tenant's building.
> Third, it cites the warranty of habitability, warns the attorney not to assume a complete defense, screens income and relief programs without deciding eligibility, and drafts a memo for attorney review."*

---

### [2:15 - 2:40] Post-Output Equity Audit: Uncovering "Silent Distress"
**Visual:** Equity Audit table or chart comparing rent burden against 311 complaint counts across NYC tracts.

**Speaker:**
> *"Responsible AI is baked into our design. Demographic columns like `audit_black_share` and `audit_hispanic_share` were strictly excluded from model prompts and ranking algorithms.
> Instead, we audited afterward. We found 32 tracts with high rent burden and high modeled filings but no open record in our data: 46% Hispanic, against 36% across all our tracts.
> Our records cover only two days, so we don't claim to know why. But requiring a record would miss these neighborhoods, which is where outreach should go."*

---

### [2:40 - 2:55] Conclusion & Data Provenance Honesty
**Visual:** Final slide showing GitHub repository, Cloud Run URL, and team summary.

**Speaker:**
> *"Our data boundaries are transparent: Census ACS and municipal 311 records are real public data; quarterly eviction filings are modeled to county court baselines.
> With Team 107's Navigator, legal-aid staff can walk into Monday with the evidence, its limits, and the next steps.
> Thank you."*
