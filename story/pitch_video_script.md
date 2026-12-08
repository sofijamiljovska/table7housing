# Pitch Video Script (3-Minute Live Screen Walkthrough)
**Challenge 02:** Affordable Housing Stability (Agents for Impact 2026)  
**Team:** Team 107 (Table 7) | **Track:** Track 1 (Today at Intake) | **Metro:** New York City  
**Target Duration:** Exactly 2:50 - 2:58 (Strict 3:00 hard cutoff)  
**Presenter:** Story Lead  

---

### [0:00 - 0:35] Hook & Problem: The Monday Morning Crisis
**Visual:** Slide 1 / Slide 2 or intake triage dashboard showing NYC crisis numbers.

**Speaker (Clear, urgent tone):**
> *"Every Monday morning in housing court, low-income families lose their homes in five-minute hallway settlements—even when their buildings have severe, illegal habitability hazards like no heat, sewage backups, or leaking ceilings.
> In New York City alone, over 45,000 eviction filings hit housing courts each year, and more than 25% of all renter households spend over half their paycheck on rent.
> Under New York law, active habitability violations legally unlock rent withholding defenses and emergency rental stabilization grants. But right-to-counsel legal-aid paralegals have only 10 minutes per family, and citizen complaints never match statutory legal language.
> For Team 107, we built the Affordable Housing Stability & Eviction Prevention Navigator—an intake decision-support copilot designed specifically for legal-aid staff to connect municipal building records to the court docket before Monday morning."*

---

### [0:35 - 1:15] Technical Architecture & Rigor: Why Vector Search + Filtering Wins
**Visual:** Architecture diagram or BigQuery query showing `VECTOR_SEARCH` and the relational filter.

**Speaker:**
> *"Our system runs on Google’s Agent Development Kit, deployed live on Cloud Run, and powered by BigQuery Vector Search and MCP.
> Here is why custom engineering was essential: if you use naive keyword searches like `LIKE '%no heat%'`, you fail in both directions. You miss real emergencies phrased as 'radiators stone cold' or 'boiler shutdown', while accidentally pulling in planted decoy cases like commercial warehouses or closed repairs.
> We built a custom tool that embeds citizen narratives using `gemini-embedding-2` in BigQuery, runs brute-force vector search, and then applies a strict relational post-filter: `property_type = 'Residential'` and `closed_date IS NULL`. This catches and explains all nine planted decoy cases.
> Furthermore, we prevented data inflation by pre-aggregating quarterly eviction filings before joining to census tracts, solving the four-times fan-out trap."*

---

### [1:15 - 2:15] Live End-to-End Walkthrough: 1300 Block of St Nicholas Ave
**Visual:** Screen-share of the live deployed chat/intake interface. Presenter pastes the scenario.

**Action:** Paste into agent:
> *"A household on the 1300 block of St Nicholas Ave has a nonpayment hearing Monday, Dec 14, with no hot water and a cold apartment."*

**Speaker:**
> *"Let's watch our agent handle a live crisis at 3:40pm on Thursday. A paralegal enters a tenant crisis on the 1300 block of St Nicholas Avenue facing a Monday nonpayment hearing.
> In seconds, the agent returns the Tenant Stabilization Brief:
> First, it corroborates four active Class C violations on that block: hot water outages on the 3rd and 4th floors, a locked boiler room, and defective fire self-closing doors.
> Second, it shows domain rigor and honest evidentiary boundaries: it explicitly cautions the attorney that while hot water outages and boiler lockouts are proven, no city record specifically says 'no heat'—preventing over-claiming in court. It also clarifies that 100-block records corroborate building conditions, not individual apartment leases.
> Third, it matches the exact NYC Housing Maintenance Code § 27-2029 for habitability defense, links the emergency rental relief bulletin—doubling available relief funds—and drafts a complete, ready-to-review legal memo for the supervising attorney."*

---

### [2:15 - 2:40] Post-Output Equity Audit: Uncovering "Silent Distress"
**Visual:** Equity Audit table or chart comparing rent burden against 311 complaint counts across NYC tracts.

**Speaker:**
> *"Responsible AI is baked into our design. Demographic columns like `audit_black_share` and `audit_hispanic_share` were strictly excluded from model prompts and ranking algorithms.
> Instead, we conducted a post-output Equity Audit. We discovered 'silent distress' tracts—areas with extreme rent burden and eviction surges that carry almost zero 311 complaints, because vulnerable and immigrant tenants fear landlord retaliation or immigration scrutiny.
> Our navigator surfaces these silent distress zones so legal aid can proactively route households to general relief funds and deploy mobile outreach before filings turn into default judgments."*

---

### [2:40 - 2:55] Conclusion & Data Provenance Honesty
**Visual:** Final slide showing GitHub repository, Cloud Run URL, and team summary.

**Speaker:**
> *"Our data boundaries are transparent: Census ACS and municipal 311 records are real public data; quarterly eviction filings are modeled to county court baselines.
> With Team 107’s Navigator, legal-aid clinics can turn a 15-minute intake panic into a defensible habitability defense and emergency relief grant before the gavel drops Monday morning.
> Thank you."*
