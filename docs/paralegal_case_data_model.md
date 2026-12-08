# Paralegal 311 Case-Tracking Data Model

**Project:** Affordable Housing Stability & Eviction Prevention Navigator (`A4I2026-challenge-housing`)  
**Scope:** Transactional (OLTP) schema design, Entity-Relationship (ER) specification, and external AI agent integration contract for legal-aid paralegals tracking, assigning, and responding to tenant intake cases.

---

## 1. System Boundary & Workflow

Our system is the **Paralegal Case-Management & Intake Portal** (transactional OLTP store — e.g., Cloud SQL PostgreSQL, AlloyDB, or Firestore). We do **not** own the external AI agent or the BigQuery analytical warehouse (`a4i_housing`).

```text
Tenant Intake ──► [Our Case Store] ──(sanitized payload)──► [External AI Agent] ──► BigQuery / Big Data
                         ▲                                           │
                         └────(priority, guidance, citations, tasks)─┘
                                             │
                                             ▼
                                   Paralegal Review & Response
```

### Ownership & Governance Boundaries

| Layer | Owner | Responsibilities | Data / Privacy Rule |
|---|---|---|---|
| **Paralegal Case Store (this schema)** | **Our team** | Intake capture, case lifecycle, paralegal assignments, unit-level PII (`case_occupants`, `building_owners`, exact `unit_number`, `street_address`), async agent run tracking, guidance storage, priority management, and paralegal action items. | Unit-level PII stays strictly inside our operational store. Only sanitized, block-level payloads are dispatched to the external AI agent. |
| **External AI Agent + BigQuery** | **External team** | Receives sanitized intake payload, researches BigQuery (`a4i_housing`) and other big-data sources, determines recommended priority, and returns structured guidance, corroborating findings, legal references, relief options, and suggested tasks. | Treated as an asynchronous external service via a versioned JSON contract (`agent_research_runs` / `agent_guidance_reports`). Our relational schema has zero hard dependencies on BigQuery internal table/column schemas. |

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    PARALEGALS ||--o{ CASES : "assigned_paralegal_id (primary)"
    PARALEGALS ||--o{ CASE_ASSIGNMENTS : "assigned_to / assigned_by"
    PARALEGALS ||--o{ CASE_NOTES : "authored_by"
    PARALEGALS ||--o{ AGENT_RESEARCH_RUNS : "triggered_by (optional)"
    PARALEGALS ||--o{ AGENT_GUIDANCE_REPORTS : "reviewed_by"
    PARALEGALS ||--o{ CASE_ACTION_ITEMS : "assigned_to"

    BUILDING_OWNERS ||--o{ BUILDINGS : "owns"
    BUILDINGS ||--o{ CASES : "located_at"

    CASES ||--o{ CASE_ASSIGNMENTS : "tracks_handoffs"
    CASES ||--o{ CASE_OCCUPANTS : "has_occupants"
    CASES ||--o{ CASE_COMPLAINT_REASONS : "alleges"
    LEGAL_COMPLAINT_REASONS ||--o{ CASE_COMPLAINT_REASONS : "categorizes"
    CASES ||--o{ CASE_NOTES : "has_timeline_notes"
    CASES ||--o{ AGENT_RESEARCH_RUNS : "spawns"
    CASES ||--o{ AGENT_GUIDANCE_REPORTS : "receives"
    CASES ||--o{ CASE_ACTION_ITEMS : "tracks_tasks"

    AGENT_RESEARCH_RUNS ||--o| AGENT_GUIDANCE_REPORTS : "produces"
    AGENT_GUIDANCE_REPORTS ||--o{ CASE_ACTION_ITEMS : "suggests"

    PARALEGALS {
        uuid paralegal_id PK
        string email UK
        string full_name
        string role
        string metro_area
        boolean is_active
        int max_active_caseload
        timestamp created_at
    }

    BUILDING_OWNERS {
        uuid owner_id PK
        string owner_type
        string legal_name
        string management_company
        string contact_phone
        string contact_email
        string mailing_address
        timestamp created_at
        timestamp updated_at
    }

    BUILDINGS {
        uuid building_id PK
        uuid owner_id FK
        string street_address
        string block_address
        string city
        string state_code
        string postal_code
        string metro_area
        string census_tract_geoid
        string property_type
        int total_units
        float latitude
        float longitude
        timestamp created_at
    }

    CASES {
        uuid case_id PK
        string case_number UK
        uuid building_id FK
        uuid assigned_paralegal_id FK
        uuid latest_research_run_id FK
        string unit_number
        string case_status
        string research_status
        string priority
        string priority_source
        text priority_rationale
        date intake_date
        datetime court_date
        string court_case_number
        string court_name_and_room
        string notice_type
        decimal monthly_rent_usd
        decimal rent_arrears_usd
        int months_in_arrears
        boolean rent_escrow_eligible
        string lease_type
        text intake_summary_text
        int version
        timestamp created_at
        timestamp updated_at
        timestamp closed_at
    }

    CASE_ASSIGNMENTS {
        uuid assignment_id PK
        uuid case_id FK
        uuid paralegal_id FK
        uuid assigned_by_paralegal_id FK
        string handoff_reason
        timestamp assigned_at
        timestamp unassigned_at
    }

    CASE_OCCUPANTS {
        uuid occupant_id PK
        uuid case_id FK
        string full_name
        string role_in_household
        boolean is_leaseholder
        boolean is_minor
        boolean has_vulnerability_flag
        string preferred_language
        string phone
        string email
        timestamp created_at
    }

    LEGAL_COMPLAINT_REASONS {
        string reason_code PK
        string display_name
        string legal_category
        string default_severity
        boolean unlocks_habitability_defense
        text description
    }

    CASE_COMPLAINT_REASONS {
        uuid case_id PK, FK
        string reason_code PK, FK
        date first_observed_date
        boolean is_ongoing
        text condition_details
    }

    CASE_NOTES {
        uuid note_id PK
        uuid case_id FK
        uuid author_paralegal_id FK
        string note_type
        text body
        timestamp created_at
    }

    AGENT_RESEARCH_RUNS {
        uuid run_id PK
        uuid case_id FK
        uuid triggered_by_paralegal_id FK
        string trigger_type
        string external_job_id
        string agent_version
        string status
        json sanitized_request_payload
        text error_message
        timestamp created_at
        timestamp started_at
        timestamp completed_at
    }

    AGENT_GUIDANCE_REPORTS {
        uuid report_id PK
        uuid run_id FK, UK
        uuid case_id FK
        boolean is_latest
        string recommended_priority
        text priority_rationale
        text executive_summary
        text guidance_markdown
        text evidentiary_caveats
        json corroborated_findings
        json legal_references
        json relief_options
        json neighborhood_context
        string review_status
        uuid reviewed_by_paralegal_id FK
        timestamp reviewed_at
        text review_notes
        timestamp created_at
    }

    CASE_ACTION_ITEMS {
        uuid action_item_id PK
        uuid case_id FK
        uuid source_report_id FK
        uuid assigned_paralegal_id FK
        string source
        string category
        string title
        text details
        string status
        date due_date
        timestamp completed_at
        timestamp created_at
    }
```

---

## 3. Core Operational Entities

### 3.1 `paralegals`
Legal-aid staff users who own, triage, and respond to intake cases.

| Column | Type | Null | Constraints / Notes |
|---|---|---|---|
| `paralegal_id` | `UUID` | No | **PK** |
| `email` | `VARCHAR(255)` | No | **UNIQUE**; login / identity key |
| `full_name` | `VARCHAR(150)` | No | Staff display name |
| `role` | `VARCHAR(32)` | No | Enum: `paralegal`, `supervising_attorney`, `intake_coordinator` |
| `metro_area` | `VARCHAR(64)` | No | Scopes staff queue to metro (e.g., `San Francisco`, `Chicago`, `New York`, `Austin`, `Baton Rouge`, `Cincinnati`) |
| `is_active` | `BOOLEAN` | No | Default `TRUE`; soft-disable prevents new assignments |
| `max_active_caseload` | `INTEGER` | Yes | Optional workload guardrail for intake routing |
| `created_at` | `TIMESTAMPTZ` | No | Default `NOW()` |

**Indexes:** `(metro_area, is_active)` for active-staff assignment pickers.

---

### 3.2 `building_owners`
Normalized landlord, LLC, or property management entity owning one or more buildings. Normalizing owners allows paralegals to spot repeat-offender landlords across multiple cases.

| Column | Type | Null | Constraints / Notes |
|---|---|---|---|
| `owner_id` | `UUID` | No | **PK** |
| `owner_type` | `VARCHAR(32)` | No | Enum: `individual`, `llc_corporation`, `public_housing_authority`, `nonprofit`, `unknown` |
| `legal_name` | `VARCHAR(255)` | No | Individual or corporate legal name on lease / property record |
| `management_company` | `VARCHAR(255)` | Yes | Third-party property manager, if distinct from owner |
| `contact_phone` | `VARCHAR(32)` | Yes | Landlord or management contact number |
| `contact_email` | `VARCHAR(255)` | Yes | Landlord or management email |
| `mailing_address` | `VARCHAR(500)` | Yes | Notice/service mailing address |
| `created_at` | `TIMESTAMPTZ` | No | Default `NOW()` |
| `updated_at` | `TIMESTAMPTZ` | No | Updated on modification |

**Indexes:** `(legal_name)` for landlord lookup and repeat-case detection.

---

### 3.3 `buildings`
Physical property record capturing both the internal street address and a 100-block coarsened address suitable for dispatching to the external AI agent.

| Column | Type | Null | Constraints / Notes |
|---|---|---|---|
| `building_id` | `UUID` | No | **PK** |
| `owner_id` | `UUID` | Yes | **FK** → `building_owners.owner_id` (nullable if owner is unknown at walk-in intake) |
| `street_address` | `VARCHAR(255)` | No | Exact building street address (kept internal; not dispatched to external research agent) |
| `block_address` | `VARCHAR(255)` | No | 100-block coarsened address (e.g., `400 Block Market St`) safe to send to external AI agent |
| `city` | `VARCHAR(100)` | No | Municipality name |
| `state_code` | `CHAR(2)` | No | Two-letter USPS state code |
| `postal_code` | `VARCHAR(10)` | Yes | 5-digit or ZIP+4 |
| `metro_area` | `VARCHAR(64)` | No | Target metropolitan area |
| `census_tract_geoid` | `CHAR(11)` | Yes | Optional 11-character string (if geocoded or enriched back from agent; always preserved as string to protect leading `'06...'` FIPS) |
| `property_type` | `VARCHAR(32)` | No | Enum: `Residential`, `Mixed-Use`, `Commercial` |
| `total_units` | `INTEGER` | Yes | Approximate unit count |
| `latitude` | `DOUBLE` | Yes | Optional geocoded latitude |
| `longitude` | `DOUBLE` | Yes | Optional geocoded longitude |
| `created_at` | `TIMESTAMPTZ` | No | Default `NOW()` |

**Indexes:** `(metro_area, block_address)`, `(owner_id)`.

---

### 3.4 `cases`
Core unit-level legal-aid intake record tracked by a primary paralegal and enriched by the external AI agent.

| Column | Type | Null | Constraints / Notes |
|---|---|---|---|
| `case_id` | `UUID` | No | **PK** |
| `case_number` | `VARCHAR(32)` | No | **UNIQUE** human-readable ID (e.g., `SF-2026-00412`) |
| `building_id` | `UUID` | No | **FK** → `buildings.building_id` |
| `assigned_paralegal_id` | `UUID` | Yes | **FK** → `paralegals.paralegal_id` (single primary assignee; nullable during initial intake) |
| `latest_research_run_id` | `UUID` | Yes | **FK** → `agent_research_runs.run_id` (quick pointer to most recent AI research run) |
| `unit_number` | `VARCHAR(32)` | No | Apartment / unit identifier (e.g., `Apt 3B`; kept internal) |
| `case_status` | `VARCHAR(32)` | No | Controlled lifecycle enum (see Section 5) |
| `research_status` | `VARCHAR(24)` | No | Enum: `pending`, `in_progress`, `guidance_ready`, `failed`, `stale` |
| `priority` | `VARCHAR(16)` | No | Enum: `critical`, `high`, `medium`, `low` (effective active priority) |
| `priority_source` | `VARCHAR(24)` | No | Enum: `intake_default`, `ai_agent`, `paralegal_override` |
| `priority_rationale` | `TEXT` | Yes | Concise explanation for the active priority (written by AI agent or paralegal override) |
| `intake_date` | `DATE` | No | Date tenant arrived or inquiry opened |
| `court_date` | `TIMESTAMPTZ` | Yes | Next scheduled housing court hearing date/time |
| `court_case_number` | `VARCHAR(64)` | Yes | Official civil/housing court docket number |
| `court_name_and_room` | `VARCHAR(150)` | Yes | Courthouse and department/room |
| `notice_type` | `VARCHAR(48)` | Yes | Enum: `3_day_nonpayment`, `14_day_nonpayment`, `holdover_no_fault`, `nuisance_cure_or_quit`, `summons_unlawful_detainer`, `none_preemptive` |
| `monthly_rent_usd` | `NUMERIC(10,2)` | Yes | Contract monthly rent (`>= 0`) |
| `rent_arrears_usd` | `NUMERIC(10,2)` | Yes | Total claimed or verified back rent (`>= 0`) |
| `months_in_arrears` | `INTEGER` | Yes | Number of unpaid rent months (`>= 0`) |
| `rent_escrow_eligible` | `BOOLEAN` | Yes | Paralegal/attorney assessment of statutory rent-escrow eligibility |
| `lease_type` | `VARCHAR(32)` | Yes | Enum: `fixed_term`, `month_to_month`, `subsidized_voucher`, `rent_controlled`, `informal_oral` |
| `intake_summary_text` | `TEXT` | No | Free-form initial intake narrative describing the tenant's crisis and conditions |
| `version` | `INTEGER` | No | Default `1`; optimistic concurrency lock incremented on every update |
| `created_at` | `TIMESTAMPTZ` | No | Default `NOW()` |
| `updated_at` | `TIMESTAMPTZ` | No | Updated on every write |
| `closed_at` | `TIMESTAMPTZ` | Yes | Populated when `case_status` enters `resolved` or `closed_withdrawn` |

**Priority Override Rule:** When an AI agent run finishes and returns `recommended_priority`, our system updates `cases.priority`, `cases.priority_rationale`, and sets `priority_source = 'ai_agent'` **only if** `priority_source != 'paralegal_override'`. If a paralegal has manually overridden priority, the agent's recommendation is still saved on `agent_guidance_reports.recommended_priority` for review without clobbering the paralegal's decision.

**Indexes:**
- `(assigned_paralegal_id, case_status, priority, court_date)` — paralegal active work queue.
- `(case_status, research_status, priority, court_date)` — clinic-wide triage board.
- `(building_id)` — multi-unit hazard lookup within the same building.

---

### 3.5 `case_assignments`
Append-only audit log of primary paralegal assignments and handoffs.

| Column | Type | Null | Constraints / Notes |
|---|---|---|---|
| `assignment_id` | `UUID` | No | **PK** |
| `case_id` | `UUID` | No | **FK** → `cases.case_id` |
| `paralegal_id` | `UUID` | No | **FK** → `paralegals.paralegal_id` (assignee) |
| `assigned_by_paralegal_id` | `UUID` | Yes | **FK** → `paralegals.paralegal_id` (assignor; null if auto-routed) |
| `handoff_reason` | `VARCHAR(255)` | Yes | Reason for reassignment (e.g., `shift_handoff`, `language_match`, `caseload_balance`, `court_coverage`) |
| `assigned_at` | `TIMESTAMPTZ` | No | Default `NOW()` |
| `unassigned_at` | `TIMESTAMPTZ` | Yes | `NULL` for the single currently active assignment |

**Invariant:** Partial unique index `UNIQUE (case_id) WHERE unassigned_at IS NULL`, synchronized with `cases.assigned_paralegal_id`.

---

### 3.6 `case_occupants`
Household members residing in the affected unit.

| Column | Type | Null | Constraints / Notes |
|---|---|---|---|
| `occupant_id` | `UUID` | No | **PK** |
| `case_id` | `UUID` | No | **FK** → `cases.case_id` |
| `full_name` | `VARCHAR(150)` | No | Occupant name (internal PII; never sent to external agent) |
| `role_in_household` | `VARCHAR(32)` | No | Enum: `primary_tenant`, `co_tenant`, `minor_dependent`, `adult_dependent`, `subtenant` |
| `is_leaseholder` | `BOOLEAN` | No | Default `FALSE` |
| `is_minor` | `BOOLEAN` | No | Default `FALSE` |
| `has_vulnerability_flag` | `BOOLEAN` | No | Default `FALSE` (e.g., elderly, disability, medical device requiring power) |
| `preferred_language` | `VARCHAR(64)` | Yes | Language needed for intake, interpreter, or outreach |
| `phone` | `VARCHAR(32)` | Yes | Direct phone |
| `email` | `VARCHAR(255)` | Yes | Direct email |
| `created_at` | `TIMESTAMPTZ` | No | Default `NOW()` |

**Indexes:** `(case_id)`.

---

### 3.7 `legal_complaint_reasons` & `case_complaint_reasons`
Controlled vocabulary of legally recognized habitability and tenant-protection grounds, joined many-to-many to `cases`.

#### `legal_complaint_reasons` (Reference Lookup)

| Column | Type | Null | Constraints / Notes |
|---|---|---|---|
| `reason_code` | `VARCHAR(48)` | No | **PK** |
| `display_name` | `VARCHAR(120)` | No | Human-readable label |
| `legal_category` | `VARCHAR(48)` | No | Enum: `implied_warranty_habitability`, `life_safety_code`, `anti_retaliation`, `unlawful_eviction_practice` |
| `default_severity` | `VARCHAR(16)` | No | Enum: `emergency`, `urgent`, `standard` |
| `unlocks_habitability_defense` | `BOOLEAN` | No | Whether corroboration supports statutory habitability / rent-escrow defenses |
| `description` | `TEXT` | No | Legal scope and examples |

#### Seed Taxonomy

| `reason_code` | `display_name` | `legal_category` | `default_severity` | `unlocks_habitability_defense` |
|---|---|---|---|---|
| `NO_HEAT_HOT_WATER` | Lack of Heat or Hot Water | `implied_warranty_habitability` | `emergency` | `TRUE` |
| `MOLD_WATER_INTRUSION` | Severe Mold or Active Water Intrusion | `implied_warranty_habitability` | `urgent` | `TRUE` |
| `SEWAGE_PLUMBING` | Raw Sewage Backup or Plumbing Failure | `implied_warranty_habitability` | `emergency` | `TRUE` |
| `ELECTRICAL_HAZARD` | Exposed Wiring / Electrical Arcing / Water on Panel | `life_safety_code` | `emergency` | `TRUE` |
| `PEST_VERMIN` | Severe Rodent or Pest Infestation | `implied_warranty_habitability` | `urgent` | `TRUE` |
| `STRUCTURAL_FIRE_SAFETY` | Structural Defect, Broken Locks, or Fire/Egress Hazard | `life_safety_code` | `emergency` | `TRUE` |
| `RETALIATION_HARASSMENT` | Landlord Retaliation After Code Report | `anti_retaliation` | `urgent` | `FALSE` |
| `UNLAWFUL_LOCKOUT_UTILITY_SHUTOFF` | Constructive Eviction / Illegal Lockout or Utility Shutoff | `unlawful_eviction_practice` | `emergency` | `TRUE` |

#### `case_complaint_reasons` (Join Table)

| Column | Type | Null | Constraints / Notes |
|---|---|---|---|
| `case_id` | `UUID` | No | **PK, FK** → `cases.case_id` |
| `reason_code` | `VARCHAR(48)` | No | **PK, FK** → `legal_complaint_reasons.reason_code` |
| `first_observed_date` | `DATE` | Yes | When the tenant reports the hazard began |
| `is_ongoing` | `BOOLEAN` | No | Default `TRUE` |
| `condition_details` | `TEXT` | Yes | Free-form details for this specific legal ground |

---

### 3.8 `case_notes`
Append-only free-form text log for ongoing paralegal communications and work, separate from the initial `cases.intake_summary_text`.

| Column | Type | Null | Constraints / Notes |
|---|---|---|---|
| `note_id` | `UUID` | No | **PK** |
| `case_id` | `UUID` | No | **FK** → `cases.case_id` |
| `author_paralegal_id` | `UUID` | No | **FK** → `paralegals.paralegal_id` |
| `note_type` | `VARCHAR(32)` | No | Enum: `intake`, `tenant_call`, `inspector_update`, `landlord_contact`, `court_prep`, `attorney_review`, `general` |
| `body` | `TEXT` | No | Free-form text content |
| `created_at` | `TIMESTAMPTZ` | No | Default `NOW()` |

**Indexes:** `(case_id, created_at DESC)`.

---

## 4. AI Agent Research & Paralegal Guidance Entities

These three tables decouple our operational schema from the external AI agent and BigQuery while giving paralegals full visibility into agent execution, versioned guidance, and actionable follow-up tasks.

### 4.1 `agent_research_runs`
Tracks every asynchronous invocation of the external AI research agent for a case (auto-triggered on intake, retried on failure, or re-run when case facts change).

| Column | Type | Null | Constraints / Notes |
|---|---|---|---|
| `run_id` | `UUID` | No | **PK** |
| `case_id` | `UUID` | No | **FK** → `cases.case_id` |
| `triggered_by_paralegal_id` | `UUID` | Yes | **FK** → `paralegals.paralegal_id` (`NULL` when auto-triggered at intake) |
| `trigger_type` | `VARCHAR(32)` | No | Enum: `auto_on_intake`, `manual_rerun`, `case_updated`, `retry` |
| `external_job_id` | `VARCHAR(128)` | Yes | Correlation ID returned by the external AI agent service (e.g., ADK session ID / Cloud Run execution ID) |
| `agent_version` | `VARCHAR(64)` | Yes | Model/agent version reported by the external service for auditability |
| `status` | `VARCHAR(24)` | No | Enum: `queued`, `running`, `completed`, `failed`, `timed_out`, `superseded` |
| `sanitized_request_payload` | `JSONB` | No | Exact PII-free payload dispatched to the external AI agent |
| `error_message` | `TEXT` | Yes | Failure/timeout details when `status IN ('failed', 'timed_out')` |
| `created_at` | `TIMESTAMPTZ` | No | Default `NOW()` |
| `started_at` | `TIMESTAMPTZ` | Yes | Timestamp agent began processing |
| `completed_at` | `TIMESTAMPTZ` | Yes | Timestamp agent returned results or failed |

**Indexes:** `(case_id, created_at DESC)`, `(status)` for monitoring active/stuck runs.

---

### 4.2 `agent_guidance_reports`
Stores the structured research output, priority recommendation, citations, and paralegal guidance returned by a completed `agent_research_runs` execution.

| Column | Type | Null | Constraints / Notes |
|---|---|---|---|
| `report_id` | `UUID` | No | **PK** |
| `run_id` | `UUID` | No | **FK, UNIQUE** → `agent_research_runs.run_id` |
| `case_id` | `UUID` | No | **FK** → `cases.case_id` |
| `is_latest` | `BOOLEAN` | No | Default `TRUE`; flipped to `FALSE` when a newer completed report arrives for the same case |
| `recommended_priority` | `VARCHAR(16)` | No | Enum: `critical`, `high`, `medium`, `low` |
| `priority_rationale` | `TEXT` | No | Why the agent assigned this priority (e.g., hearing in 72h + active heat/electrical hazard) |
| `executive_summary` | `TEXT` | No | Short summary for the paralegal triage card |
| `guidance_markdown` | `TEXT` | No | Full paralegal guidance & drafted intake corroboration memo |
| `evidentiary_caveats` | `TEXT` | No | Explicit boundaries reported by the agent (e.g., 100-block 311 match vs. unit-level proof; modeled neighborhood baselines) |
| `corroborated_findings` | `JSONB` | Yes | Array of external 311 / public-record findings returned by the agent (including both corroborated matches and excluded near-misses/reasons) |
| `legal_references` | `JSONB` | Yes | Array of applicable statutes/ordinances returned by the agent (citations, titles, deadlines) |
| `relief_options` | `JSONB` | Yes | Array of rental relief programs returned by the agent (program names, eligibility fit, habitability requirement, intake URLs) |
| `neighborhood_context` | `JSONB` | Yes | Optional tract/neighborhood context summary returned by the agent |
| `review_status` | `VARCHAR(24)` | No | Enum: `pending_review`, `accepted`, `partially_accepted`, `rejected` |
| `reviewed_by_paralegal_id` | `UUID` | Yes | **FK** → `paralegals.paralegal_id` |
| `reviewed_at` | `TIMESTAMPTZ` | Yes | Timestamp of paralegal sign-off |
| `review_notes` | `TEXT` | Yes | Paralegal notes on what was accepted or adjusted |
| `created_at` | `TIMESTAMPTZ` | No | Default `NOW()` |

**Invariant:** Partial unique index `UNIQUE (case_id) WHERE is_latest = TRUE`.

---

### 4.3 `case_action_items`
Trackable follow-up checklist for the paralegal, seeded automatically from the AI agent's suggested next steps or created manually by staff.

| Column | Type | Null | Constraints / Notes |
|---|---|---|---|
| `action_item_id` | `UUID` | No | **PK** |
| `case_id` | `UUID` | No | **FK** → `cases.case_id` |
| `source_report_id` | `UUID` | Yes | **FK** → `agent_guidance_reports.report_id` (`NULL` if manually created by a paralegal) |
| `assigned_paralegal_id` | `UUID` | Yes | **FK** → `paralegals.paralegal_id` |
| `source` | `VARCHAR(16)` | No | Enum: `ai_agent`, `paralegal` |
| `category` | `VARCHAR(32)` | No | Enum: `verify_311`, `file_new_311`, `apply_relief_fund`, `court_filing`, `tenant_followup`, `attorney_escalation`, `other` |
| `title` | `VARCHAR(200)` | No | Short actionable step (e.g., *"Submit Emergency Habitability Relief referral before Friday"*) |
| `details` | `TEXT` | Yes | Supporting instructions, links, or checklist context |
| `status` | `VARCHAR(24)` | No | Enum: `open`, `in_progress`, `completed`, `dismissed` |
| `due_date` | `DATE` | Yes | Target completion date (often anchored to `cases.court_date`) |
| `completed_at` | `TIMESTAMPTZ` | Yes | Populated when `status = 'completed'` |
| `created_at` | `TIMESTAMPTZ` | No | Default `NOW()` |

**Indexes:** `(case_id, status, due_date)`, `(assigned_paralegal_id, status, due_date)`.

---

## 5. Case Status State Machine

```mermaid
stateDiagram-v2
    [*] --> new_intake
    new_intake --> agent_researching : Auto-spin up AI agent
    agent_researching --> ready_for_triage : Agent returns guidance & priority
    agent_researching --> research_failed : Agent error / timeout
    research_failed --> agent_researching : Retry agent run
    research_failed --> ready_for_triage : Paralegal proceeds manually
    ready_for_triage --> in_progress : Paralegal assigned & reviewing
    in_progress --> agent_researching : New facts added (re-run agent)
    in_progress --> attorney_review : Escalate brief for attorney review
    in_progress --> hearing_scheduled : Prepare court defense
    attorney_review --> hearing_scheduled : Approved for hearing
    attorney_review --> resolved : Settled / relief secured
    hearing_scheduled --> resolved : Judgment / settlement / dismissal
    new_intake --> closed_withdrawn : Tenant withdrew / out of scope
    ready_for_triage --> closed_withdrawn : Tenant withdrew / unreachable
    in_progress --> closed_withdrawn : Tenant withdrew
    resolved --> [*]
    closed_withdrawn --> [*]
```

---

## 6. External AI Agent Integration Contract

Because we do not own the AI agent or BigQuery, communication between our case store and the external AI agent uses a strict, PII-safe JSON contract.

### 6.1 Outbound Dispatch Payload (`agent_research_runs.sanitized_request_payload`)
Sent when a case is created or re-run. Excludes `case_occupants` names/contacts, `building_owners` contacts, exact `street_address`, and `unit_number`:

```json
{
  "run_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "case_id": "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4bed",
  "metro_area": "San Francisco",
  "state_code": "CA",
  "block_address": "400 Block Eddy St",
  "property_type": "Residential",
  "census_tract_geoid": "06075012501",
  "legal_complaint_reasons": ["NO_HEAT_HOT_WATER", "ELECTRICAL_HAZARD"],
  "court_date": "2026-12-14T09:00:00-08:00",
  "notice_type": "3_day_nonpayment",
  "monthly_rent_usd": 1850.00,
  "rent_arrears_usd": 3700.00,
  "household_has_minors": true,
  "household_has_vulnerability": false,
  "scrubbed_intake_narrative": "Radiators have been ice cold for two weeks and water from upstairs is dripping near the kitchen fuse box. Nonpayment hearing Monday."
}
```

### 6.2 Inbound Guidance Payload (Persisted to `agent_guidance_reports` + `cases` + `case_action_items`)

```json
{
  "run_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "agent_version": "housing-navigator-v1.2",
  "recommended_priority": "critical",
  "priority_rationale": "Hearing in < 72h combined with active residential heat and electrical water-intrusion hazards.",
  "executive_summary": "Two open residential 311 heat/electrical complaints corroborate block conditions; household qualifies for habitability-contingent relief.",
  "guidance_markdown": "## Intake Corroboration Memo\n...",
  "evidentiary_caveats": "311 records corroborate 100-block conditions, not unit-level inspections. Tract eviction counts are modeled baselines.",
  "corroborated_findings": [
    {
      "external_id": "311-SF-88412",
      "disposition": "corroborated",
      "block_address": "400 Block Eddy St",
      "status": "Open - Assigned",
      "summary": "No heat and water leaking near electrical panel"
    },
    {
      "external_id": "DECOY-SF-01",
      "disposition": "excluded",
      "exclusion_reason": "Commercial property (warehouse); ineligible for residential habitability relief"
    }
  ],
  "legal_references": [
    {
      "citation": "Cal. Civ. Code § 1941.1",
      "title": "Implied Warranty of Habitability",
      "summary": "Requires functional heating and safe electrical wiring."
    }
  ],
  "relief_options": [
    {
      "program_name": "SF Emergency Habitability Stabilization Fund",
      "requires_open_habitability_case": true,
      "eligibility_assessment": "likely_eligible",
      "intake_url": "https://example.org/sf-relief"
    }
  ],
  "neighborhood_context": {
    "census_tract_geoid": "06075012501",
    "severe_rent_burden_pct": 24.8,
    "annual_modeled_eviction_filings": 64
  },
  "suggested_action_items": [
    {
      "category": "apply_relief_fund",
      "title": "Submit SF Emergency Habitability Stabilization Fund referral",
      "due_date": "2026-12-11"
    },
    {
      "category": "court_filing",
      "title": "Attach 100-block 311 corroboration and unit photos to Monday defense packet",
      "due_date": "2026-12-13"
    }
  ]
}
```

---

## 7. Key Operational Guardrails

1. **Stale Guidance Detection:** Whenever a paralegal updates key case facts (`legal_complaint_reasons`, `court_date`, `intake_summary_text`, or `building_id`), set `cases.research_status = 'stale'` so the UI prompts a one-click re-run of the external AI agent.
2. **Optimistic Concurrency Control:** Every `UPDATE cases ... WHERE case_id = :id AND version = :expected_version` increments `version = version + 1`, preventing paralegals or background agent callbacks from silently overwriting each other's edits.
3. **Human-in-the-Loop Authority:** The external AI agent advises — it never auto-closes cases, auto-denies eligibility, or overwrites a `paralegal_override` priority. Paralegals explicitly review `agent_guidance_reports` (`review_status`) and manage `case_action_items`.
4. **Repeat-Building & Repeat-Owner Visibility:** Grouping `cases` by `building_id` or `buildings.owner_id` surfaces systemic building crises and repeat-offender landlords immediately during triage.
