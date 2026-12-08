# Story Lane — Team 107 (Table 7)

**Challenge 02:** Affordable Housing Stability & Eviction Prevention Navigator  
**Track 1:** Today at Intake  
**Metro:** New York  
**Target User:** Legal-Aid Paralegal (Human-in-the-loop, decision support, not legal advice)

---

## 🎯 Submission Deliverables Checklist (AngelHack Portal)
**Submission Portal:** https://portal.angelhack.com/a4i-console

- [ ] **1. Public GitHub Repository Link:** `https://github.com/sofijamiljovska/table7housing`
- [ ] **2. Google Skills Project Link:** Live deployed agent URL on Cloud Run / Agent Runtime
- [ ] **3. Pitch Deck:** (PDF/Slides covering problem, NYC metro & Track 1, architecture, data provenance, Equity Audit numbers, and honest boundaries)
- [ ] **4. Pitch Video (<= 3:00 max):** Screen-share walkthrough narrating live end-to-end run of deployed agent

---

## 🏆 How Judges Score (Rubric Alignment)

| Dimension | Weight | Key Question & What We Must Prove |
|---|---:|---|
| **Impact & Insight** | 30% | Would a right-to-counsel paralegal actually use this on Monday morning? Solves triage under extreme time pressure. |
| **Technical Execution** | 30% | Working Python ADK agent, BigQuery MCP server, custom tool (`AI.EMBED` + `VECTOR_SEARCH`), Cloud Run deployment. |
| **Rigor & Judgment** | 25% | **Critical:** Avoided 4x quarterly join trap; filtered out `DECOY-*` rows; honest data provenance (real Census/311 vs. modeled filings); `audit_*` Equity Audit reported with numbers. |
| **Craft & Communication** | 15% | Under 3-minute crisp video, clear narrative, justified paralegal-facing UI. |
| **Bonus: Range** | +10% | Pre-hearing deadline weighting, handling 311 under-reporting fallback, or structured intake drafter. |

---

## 📁 Story Lane Files
- [`pitch_deck_outline.md`](pitch_deck_outline.md) — Comprehensive slide-by-slide guide aligned with the rubric
- [`pitch_video_script.md`](pitch_video_script.md) — Timed 3-minute screen-recording walkthrough script
- [`data_provenance_and_boundaries.md`](data_provenance_and_boundaries.md) — Exact facts on real vs. modeled vs. planted data and evidentiary limitations
