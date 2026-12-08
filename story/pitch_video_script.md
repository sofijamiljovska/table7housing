# Pitch Video Script (3-Minute Screen Walkthrough) — Team 107

**Maximum Time:** 3:00 (Hard limit for judges)  
**Speaker:** Story Lead / Presenter  
**Visuals:** Live screen-share of the deployed agent interface and BigQuery architecture  

---

### [0:00 - 0:35] The Problem & The Monday Morning Crisis
- **Screen:** Title slide or intake interface with intake problem statement.
- **Voiceover:**
  > *"Every Monday morning in housing court, low-income families lose their homes in five-minute hallway settlements—even when their buildings have documented, illegal habitability hazards like no heat or sewage leaks. Under New York law, these violations unlock emergency rental grants and statutory rent withholding defenses. But legal-aid paralegals have only minutes per family, and connecting messy 311 logs to court dockets under a clock is an overwhelming manual triage bottleneck.*
  > *For Team 107, we built the Affordable Housing Stability & Eviction Prevention Navigator for New York City, designed specifically as an intake decision-support tool for legal-aid staff."*

---

### [0:35 - 1:15] Technical Architecture & Rigor
- **Screen:** Architecture diagram or BigQuery query console showing `VECTOR_SEARCH` and post-filter.
- **Voiceover:**
  > *"Our agent runs on Google’s Agent Development Kit, deployed live on Cloud Run, and backed by BigQuery Vector Search and MCP.*
  > *We built strict domain judgment into our custom tool: citizen complaints describe hazards in everyday language, so we use `AI.EMBED` with `gemini-embedding-2` for semantic search. But vector search alone falls for planted decoy cases—such as commercial boiler shutdowns or resolved repairs.*
  > *Our custom tool applies a relational post-filter enforcing residential property types and active, unclosed dates, automatically catching and explaining why all nine decoy test cases are excluded.*
  > *We also avoided the critical 4x quarterly join trap by pre-aggregating eviction filings before joining to census tracts."*

---

### [1:15 - 2:20] Live End-to-End Walkthrough (1300 Block of St Nicholas Ave)
- **Screen:** Live web interface / chat interaction with the agent.
- **Action:** Paste the intake narrative:
  > *"A household on the 1300 block of St Nicholas Ave has a nonpayment hearing Monday, Dec 14, with no hot water and a cold apartment."*
- **Voiceover:**
  > *"Let's see it live at 4pm on a Thursday. An intake paralegal receives this crisis on the 1300 block of St Nicholas Avenue.*
  > *In seconds, our agent returns the Tenant Stabilization Brief:*
  > *First, it corroborates four active Class C violations on that block: hot water outages, locked boiler room, and defective self-closing doors.*
  > *Second, it demonstrates honesty and boundaries: it explicitly cautions that while no hot water and boiler lockouts are proven, no city record explicitly states 'no heat,' and 100-block records corroborate building conditions, not unit-level leases.*
  > *Third, it matches the exact NYC Housing Maintenance Code statute for habitability defenses, links the emergency rental relief bulletin, and drafts a ready-to-sign intake memo for the supervising attorney."*

---

### [2:20 - 2:45] Post-Output Equity Audit
- **Screen:** Table or chart showing the tract rent burden vs. 311 reporting rates.
- **Voiceover:**
  > *"Because equity matters, we strictly separated demographic data from our model inputs. We ran a post-output Equity Audit comparing census tract rent burden with open 311 complaints. We identified that high-rent-burden tracts often suffer from 311 under-reporting because vulnerable tenants fear retaliation. Our navigator highlights these 'silent distress' areas so legal-aid teams can provide relief routing even when city inspection tickets are missing."*

---

### [2:45 - 3:00] Conclusion & Submission
- **Screen:** Final summary slide with links to GitHub, live Cloud Run URL, and team credits.
- **Voiceover:**
  > *"Data provenance is clear: Census data and 311 logs are real public records; quarterly filings are modeled to county baselines. With Team 107’s Navigator, legal-aid clinics can turn a 15-minute panic into a defensible habitability defense before the gavel drops Monday morning. Thank you."*
