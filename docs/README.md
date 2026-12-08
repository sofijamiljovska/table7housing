# docs/

Architecture, data modeling, and workflow documentation for the **Affordable Housing Stability & Eviction Prevention Navigator** (Agents for Impact 2026 — Team 107).

---

## Documents in this folder

| Document | Format | Description |
|---|---|---|
| [`paralegal_intake_workflow.md`](paralegal_intake_workflow.md) | Markdown Guide | The 20-minute paralegal dialogue: 7 critical questions, underlying query engines, decoy explainability, and evidentiary limits |
| [`paralegal_case_data_model.md`](paralegal_case_data_model.md) | Markdown Specification | Complete schema specification and data model for legal-aid case management, tracking intake sessions, agent research runs, guidance reports, and action items |
| [`erd.svg`](erd.svg) | SVG Diagram | High-resolution Entity-Relationship Diagram (ERD) mapping the relational and operational entities in the paralegal workflow |
| [`state.svg`](state.svg) | SVG Diagram | State machine transition diagram illustrating the case lifecycle from initial intake triage to attorney review and court resolution |

---

## Architecture Highlights

### 1. Operational & Analytical Schema Separation
The data model cleanly isolates sensitive operational case tracking (intake notes, tenant names, household PII) in a dedicated case management schema (`CASE_MGMT`) from public municipal open data (`MUNICIPAL_DATA`), ensuring:
- **No PII in AI Prompts**: Tenant personal identifiable information is never passed into BigQuery embedding models or Gemini LLM prompts.
- **Auditable Agent Runs**: Every query made by the ADK agent is logged with token consumption, tool invocation parameters, and resulting Tenant Stabilization Briefs for attorney review.

### 2. Entity-Relationship Model (`erd.svg`)
Maps core entities:
- **`PARALEGALS`**: Legal-aid staff assigned to incoming tenant cases.
- **`CASES`**: Individual housing court eviction disputes, tracking court hearing dates, notice types, rent arrears, and priority tier.
- **`AGENT_RESEARCH_RUNS`**: Tracks agent invocations, query problem statements, model parameters, and execution latency.
- **`AGENT_GUIDANCE_REPORTS`**: Generated Tenant Stabilization Briefs, linking corroborated 311 records, matched emergency relief programs, and statutory habitability defenses.
- **`CASE_ACTION_ITEMS`**: Actionable tasks generated for paralegals and staff attorneys (e.g., file rent escrow motion, apply for HRA One-Shot Deal).

### 3. Case Lifecycle State Machine (`state.svg`)
Tracks the end-to-end legal-aid triage pipeline:
1. `NEW_INTAKE`: Crisis details submitted at walk-in legal clinic.
2. `RESEARCH_TRIGGERED`: Automated ADK agent research initiated over municipal records.
3. `BRIEF_GENERATED`: AI compiles corroborated records, exclusions, statutes, and fund matches.
4. `ATTORNEY_REVIEW`: Supervising attorney validates citations and confirms legal strategy (Human-In-The-Loop).
5. `HEARING_PREP`: Relief applications submitted and statutory habitability defense verified before court.
6. `RESOLVED`: Case outcome recorded (settled with repairs ordered, grant approved, eviction dismissed).
