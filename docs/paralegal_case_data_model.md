# Paralegal 311 Case-Tracking Data Model (Snowflake Unified PoC)

**Project:** Affordable Housing Stability & Eviction Prevention Navigator (`A4I2026-challenge-housing`)  
**Scope:** Hackathon PoC unified data model, schema specification, and AI agent integration contract running **100% on Snowflake**. Covers both operational case tracking (OLTP-lite) and housing/311 analytical data (OLAP) in a single Snowflake database.

---

## 1. Database

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                              SNOWFLAKE (A4I_HOUSING)                                   │
│                                                                                        │
│   ┌─────────────────────────────────────┐    ┌─────────────────────────────────────┐   │
│   │        SCHEMA: CASE_MGMT            │    │       SCHEMA: MUNICIPAL_DATA        │   │
│   │        (Operational Web Data)       │    │       (Open Data & Analytics)       │   │
│   │                                     │    │                                     │   │
│   │  • PARALEGALS                       │    │  • MUNICIPAL_311_COMPLAINTS         │   │
│   │  • BUILDING_OWNERS                  │    │  • BUILDINGS_REGISTRY               │   │
│   │  • CASES                            │    │  • HOUSING_COURT_CALENDAR           │   │
│   │  • CASE_OCCUPANTS (PII)             │    │  • ACS_TRACT_TENURE                 │   │
│   │  • CASE_COMPLAINT_REASONS           │    │  • RELIEF_PROGRAMS                  │   │
│   │  • CASE_NOTES                       │    │                                     │   │
│   │  • AGENT_RESEARCH_RUNS              │    │                                     │   │
│   │  • AGENT_GUIDANCE_REPORTS           │    │                                     │   │
│   │  • CASE_ACTION_ITEMS                │    │                                     │   │
│   └──────────────────▲──────────────────┘    └──────────────────┬──────────────────┘   │
│                      │ Read / Write                             │ Read Only            │
└──────────────────────┼──────────────────────────────────────────┼──────────────────────┘
                       │                                          │
       ┌───────────────┴───────────────┐          ┌───────────────┴───────────────┐
       │     Paralegal Web Console     │          │    AI Research Agent Worker   │
       │ (Streamlit in Snowflake / App)│          │  (Python ADK / Cortex / REST) │
       └───────────────────────────────┘          └───────────────────────────────┘
```

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    PARALEGALS ||--o{ CASES : "assigned_paralegal_id (primary)"
    PARALEGALS ||--o{ CASE_ASSIGNMENTS : "assigned_to / assigned_by"
    PARALEGALS ||--o{ CASE_NOTES : "authored_by"
    PARALEGALS ||--o{ AGENT_RESEARCH_RUNS : "triggered_by"
    PARALEGALS ||--o{ AGENT_GUIDANCE_REPORTS : "reviewed_by"
    PARALEGALS ||--o{ CASE_ACTION_ITEMS : "assigned_to"

    BUILDING_OWNERS ||--o{ CASES : "owns_property_for"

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
        varchar paralegal_id PK
        varchar email UK
        varchar full_name
        varchar role
        varchar metro_area
        boolean is_active
        number max_active_caseload
        timestamp_tz created_at
    }

    CASES {
        varchar case_id PK
        varchar case_number UK
        varchar owner_id FK
        varchar assigned_paralegal_id FK
        varchar latest_research_run_id FK
        varchar building_id
        varchar street_address
        varchar block_address
        varchar city
        varchar state_code
        varchar postal_code
        varchar metro_area
        varchar unit_number
        varchar case_status
        varchar research_status
        varchar priority
        varchar priority_source
        varchar priority_rationale
        date intake_date
        timestamp_tz court_date
        varchar court_case_number
        varchar court_name_and_room
        varchar notice_type
        number monthly_rent_usd
        number rent_arrears_usd
        number months_in_arrears
        boolean rent_escrow_eligible
        varchar lease_type
        varchar intake_summary_text
        number version
        timestamp_tz created_at
        timestamp_tz updated_at
        timestamp_tz closed_at
    }

    CASE_ASSIGNMENTS {
        varchar assignment_id PK
        varchar case_id FK
        varchar paralegal_id FK
        varchar assigned_by_paralegal_id FK
        varchar handoff_reason
        timestamp_tz assigned_at
        timestamp_tz unassigned_at
    }

    CASE_OCCUPANTS {
        varchar occupant_id PK
        varchar case_id FK
        varchar full_name
        varchar role_in_household
        boolean is_leaseholder
        boolean is_minor
        boolean has_vulnerability_flag
        varchar preferred_language
        varchar phone
        varchar email
        timestamp_tz created_at
    }

    LEGAL_COMPLAINT_REASONS {
        varchar reason_code PK
        varchar display_name
        varchar legal_category
        varchar default_severity
        boolean unlocks_habitability_defense
        varchar description
    }

    CASE_COMPLAINT_REASONS {
        varchar case_id PK, FK
        varchar reason_code PK, FK
        date first_observed_date
        boolean is_ongoing
        varchar condition_details
    }

    CASE_NOTES {
        varchar note_id PK
        varchar case_id FK
        varchar author_paralegal_id FK
        varchar note_type
        varchar body
        timestamp_tz created_at
    }

    AGENT_RESEARCH_RUNS {
        varchar run_id PK
        varchar case_id FK
        varchar triggered_by_paralegal_id FK
        varchar trigger_type
        varchar external_job_id
        varchar agent_version
        varchar status
        variant sanitized_request_payload
        varchar error_message
        timestamp_tz created_at
        timestamp_tz started_at
        timestamp_tz completed_at
    }

    AGENT_GUIDANCE_REPORTS {
        varchar report_id PK
        varchar run_id FK, UK
        varchar case_id FK
        boolean is_latest
        varchar recommended_priority
        varchar priority_rationale
        varchar executive_summary
        varchar guidance_markdown
        varchar evidentiary_caveats
        variant corroborated_findings
        variant legal_references
        variant relief_options
        variant neighborhood_context
        varchar review_status
        varchar reviewed_by_paralegal_id FK
        timestamp_tz reviewed_at
        varchar review_notes
        timestamp_tz created_at
    }

    CASE_ACTION_ITEMS {
        varchar action_item_id PK
        varchar case_id FK
        varchar source_report_id FK
        varchar assigned_paralegal_id FK
        varchar source
        varchar category
        varchar title
        varchar details
        varchar status
        date due_date
        timestamp_tz completed_at
        timestamp_tz created_at
    }
```

---

## 3. Snowflake DDL Specification (`CASE_MGMT` Schema)

> [!NOTE]
> In Snowflake, `PRIMARY KEY` and `FOREIGN KEY` constraints are **informational (NOT ENFORCED)**. For a hackathon PoC, we declare them for documentation, BI clarity, and optimizer hints, while business logic and transactional integrity are enforced by clean application-layer writes or `MERGE` statements.

```sql
CREATE DATABASE IF NOT EXISTS A4I_HOUSING;
CREATE SCHEMA IF NOT EXISTS A4I_HOUSING.CASE_MGMT;
USE SCHEMA A4I_HOUSING.CASE_MGMT;

-- 3.1 Paralegals Staff Table
CREATE TABLE IF NOT EXISTS paralegals (
    paralegal_id VARCHAR(36) DEFAULT UUID_STRING() PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL,
    role VARCHAR(32) NOT NULL, -- 'paralegal', 'supervising_attorney', 'intake_coordinator'
    metro_area VARCHAR(64) NOT NULL, -- 'New York', 'San Francisco', 'Chicago'
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    max_active_caseload NUMBER(4,0) DEFAULT 25,
    created_at TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP()
);

-- 3.2 Normalized Landlords & Property Owners
CREATE TABLE IF NOT EXISTS building_owners (
    owner_id VARCHAR(36) DEFAULT UUID_STRING() PRIMARY KEY,
    owner_type VARCHAR(32) NOT NULL, -- 'individual', 'llc_corporation', 'public_housing_authority'
    legal_name VARCHAR(255) NOT NULL,
    management_company VARCHAR(255),
    contact_phone VARCHAR(32),
    contact_email VARCHAR(255),
    mailing_address VARCHAR(500),
    created_at TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP(),
    updated_at TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP()
);

-- 3.3 Core Cases Table
CREATE TABLE IF NOT EXISTS cases (
    case_id VARCHAR(36) DEFAULT UUID_STRING() PRIMARY KEY,
    case_number VARCHAR(32) NOT NULL UNIQUE, -- e.g. 'NYC-2026-00107'
    owner_id VARCHAR(36) REFERENCES building_owners(owner_id),
    assigned_paralegal_id VARCHAR(36) REFERENCES paralegals(paralegal_id),
    latest_research_run_id VARCHAR(36),
    building_id VARCHAR(128), -- links to MUNICIPAL_DATA.BUILDINGS_REGISTRY
    street_address VARCHAR(255) NOT NULL, -- PII kept in CASE_MGMT
    block_address VARCHAR(255) NOT NULL,  -- Coarsened 100-block (e.g. '1300 Block St Nicholas Ave')
    city VARCHAR(100) NOT NULL,
    state_code VARCHAR(2) NOT NULL,
    postal_code VARCHAR(10),
    metro_area VARCHAR(64) NOT NULL,
    unit_number VARCHAR(32) NOT NULL,
    case_status VARCHAR(32) NOT NULL DEFAULT 'new_intake',
    research_status VARCHAR(24) NOT NULL DEFAULT 'pending', -- 'pending', 'in_progress', 'guidance_ready', 'failed', 'stale'
    priority VARCHAR(16) NOT NULL DEFAULT 'medium',          -- 'critical', 'high', 'medium', 'low'
    priority_source VARCHAR(24) NOT NULL DEFAULT 'intake_default', -- 'intake_default', 'ai_agent', 'paralegal_override'
    priority_rationale VARCHAR(1000),
    intake_date DATE NOT NULL DEFAULT CURRENT_DATE(),
    court_date TIMESTAMP_TZ,
    court_case_number VARCHAR(64),
    court_name_and_room VARCHAR(150),
    notice_type VARCHAR(48), -- '3_day_nonpayment', '14_day_nonpayment', 'holdover_no_fault', etc.
    monthly_rent_usd NUMBER(10,2),
    rent_arrears_usd NUMBER(10,2),
    months_in_arrears NUMBER(4,0),
    rent_escrow_eligible BOOLEAN DEFAULT FALSE,
    lease_type VARCHAR(32),
    intake_summary_text VARCHAR(4000) NOT NULL,
    version NUMBER(10,0) NOT NULL DEFAULT 1, -- Optimistic concurrency counter
    created_at TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP(),
    updated_at TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP(),
    closed_at TIMESTAMP_TZ
);

-- 3.4 Case Assignments History
CREATE TABLE IF NOT EXISTS case_assignments (
    assignment_id VARCHAR(36) DEFAULT UUID_STRING() PRIMARY KEY,
    case_id VARCHAR(36) NOT NULL REFERENCES cases(case_id),
    paralegal_id VARCHAR(36) NOT NULL REFERENCES paralegals(paralegal_id),
    assigned_by_paralegal_id VARCHAR(36) REFERENCES paralegals(paralegal_id),
    handoff_reason VARCHAR(255),
    assigned_at TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP(),
    unassigned_at TIMESTAMP_TZ
);

-- 3.5 Household Occupants (PII)
CREATE TABLE IF NOT EXISTS case_occupants (
    occupant_id VARCHAR(36) DEFAULT UUID_STRING() PRIMARY KEY,
    case_id VARCHAR(36) NOT NULL REFERENCES cases(case_id),
    full_name VARCHAR(150) NOT NULL,
    role_in_household VARCHAR(32) NOT NULL DEFAULT 'primary_tenant',
    is_leaseholder BOOLEAN NOT NULL DEFAULT FALSE,
    is_minor BOOLEAN NOT NULL DEFAULT FALSE,
    has_vulnerability_flag BOOLEAN NOT NULL DEFAULT FALSE,
    preferred_language VARCHAR(64) DEFAULT 'English',
    phone VARCHAR(32),
    email VARCHAR(255),
    created_at TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP()
);

-- 3.6 Legal Habitability Taxonomy & Join Table
CREATE TABLE IF NOT EXISTS legal_complaint_reasons (
    reason_code VARCHAR(48) PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL,
    legal_category VARCHAR(48) NOT NULL,
    default_severity VARCHAR(16) NOT NULL,
    unlocks_habitability_defense BOOLEAN NOT NULL DEFAULT TRUE,
    description VARCHAR(1000) NOT NULL
);

CREATE TABLE IF NOT EXISTS case_complaint_reasons (
    case_id VARCHAR(36) NOT NULL REFERENCES cases(case_id),
    reason_code VARCHAR(48) NOT NULL REFERENCES legal_complaint_reasons(reason_code),
    first_observed_date DATE,
    is_ongoing BOOLEAN NOT NULL DEFAULT TRUE,
    condition_details VARCHAR(2000),
    PRIMARY KEY (case_id, reason_code)
);

-- 3.7 Paralegal Case Notes
CREATE TABLE IF NOT EXISTS case_notes (
    note_id VARCHAR(36) DEFAULT UUID_STRING() PRIMARY KEY,
    case_id VARCHAR(36) NOT NULL REFERENCES cases(case_id),
    author_paralegal_id VARCHAR(36) NOT NULL REFERENCES paralegals(paralegal_id),
    note_type VARCHAR(32) NOT NULL DEFAULT 'general',
    body VARCHAR(4000) NOT NULL,
    created_at TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP()
);

-- 3.8 AI Research Runs (Dispatched Jobs)
CREATE TABLE IF NOT EXISTS agent_research_runs (
    run_id VARCHAR(36) DEFAULT UUID_STRING() PRIMARY KEY,
    case_id VARCHAR(36) NOT NULL REFERENCES cases(case_id),
    triggered_by_paralegal_id VARCHAR(36) REFERENCES paralegals(paralegal_id),
    trigger_type VARCHAR(32) NOT NULL DEFAULT 'auto_on_intake',
    external_job_id VARCHAR(128),
    agent_version VARCHAR(64) DEFAULT 'v1.0-poc',
    status VARCHAR(24) NOT NULL DEFAULT 'queued', -- 'queued', 'running', 'completed', 'failed'
    sanitized_request_payload VARIANT NOT NULL,   -- Native Snowflake JSON VARIANT
    error_message VARCHAR(2000),
    created_at TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP(),
    started_at TIMESTAMP_TZ,
    completed_at TIMESTAMP_TZ
);

-- 3.9 AI Guidance Reports (Agent Results & Citations)
CREATE TABLE IF NOT EXISTS agent_guidance_reports (
    report_id VARCHAR(36) DEFAULT UUID_STRING() PRIMARY KEY,
    run_id VARCHAR(36) NOT NULL UNIQUE REFERENCES agent_research_runs(run_id),
    case_id VARCHAR(36) NOT NULL REFERENCES cases(case_id),
    is_latest BOOLEAN NOT NULL DEFAULT TRUE,
    recommended_priority VARCHAR(16) NOT NULL,
    priority_rationale VARCHAR(1000) NOT NULL,
    executive_summary VARCHAR(2000) NOT NULL,
    guidance_markdown VARCHAR(16777216) NOT NULL, -- Full memo text (up to 16MB in Snowflake)
    evidentiary_caveats VARCHAR(2000) NOT NULL,
    corroborated_findings VARIANT,               -- Array of 311 violation records + decoys
    legal_references VARIANT,                    -- Array of statutory citations
    relief_options VARIANT,                      -- Array of rental stabilization programs
    neighborhood_context VARIANT,                -- Census tract & eviction stats
    review_status VARCHAR(24) NOT NULL DEFAULT 'pending_review', -- 'pending_review', 'accepted', 'rejected'
    reviewed_by_paralegal_id VARCHAR(36) REFERENCES paralegals(paralegal_id),
    reviewed_at TIMESTAMP_TZ,
    review_notes VARCHAR(2000),
    created_at TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP()
);

-- 3.10 Paralegal Action Checklist
CREATE TABLE IF NOT EXISTS case_action_items (
    action_item_id VARCHAR(36) DEFAULT UUID_STRING() PRIMARY KEY,
    case_id VARCHAR(36) NOT NULL REFERENCES cases(case_id),
    source_report_id VARCHAR(36) REFERENCES agent_guidance_reports(report_id),
    assigned_paralegal_id VARCHAR(36) REFERENCES paralegals(paralegal_id),
    source VARCHAR(16) NOT NULL DEFAULT 'ai_agent', -- 'ai_agent', 'paralegal'
    category VARCHAR(32) NOT NULL,
    title VARCHAR(255) NOT NULL,
    details VARCHAR(2000),
    status VARCHAR(24) NOT NULL DEFAULT 'open',     -- 'open', 'in_progress', 'completed', 'dismissed'
    due_date DATE,
    completed_at TIMESTAMP_TZ,
    created_at TIMESTAMP_TZ NOT NULL DEFAULT CURRENT_TIMESTAMP()
);
```

---

## 4. Querying Semi-Structured Data in Snowflake (`VARIANT`)

One of the biggest advantages of Snowflake for this PoC is handling structured guidance and citations via `VARIANT` without complex serialization:

### 4.1 Direct Dot-Notation Lookups
```sql
-- Read executive summary, priority, and first relief option URL
SELECT 
    r.report_id,
    r.recommended_priority,
    r.relief_options[0]:program_name::STRING AS primary_relief_program,
    r.relief_options[0]:intake_url::STRING AS relief_intake_url
FROM agent_guidance_reports r
WHERE r.case_id = :case_id AND r.is_latest = TRUE;
```

### 4.2 Flattening Corroborated 311 Records
```sql
-- Unpack findings directly in SQL to populate a triage UI table
SELECT 
    r.case_id,
    f.value:external_id::STRING AS request_id,
    f.value:disposition::STRING AS disposition,
    f.value:summary::STRING AS violation_summary,
    f.value:exclusion_reason::STRING AS exclusion_reason
FROM agent_guidance_reports r,
LATERAL FLATTEN(input => r.corroborated_findings) f
WHERE r.case_id = :case_id AND r.is_latest = TRUE;
```

---

## 5. Hackathon Operational Patterns (Handling Constraints & Concurrency)

Because Snowflake is an analytical data platform handling web operational data for this PoC, follow these five battle-tested patterns:

### 5.1 Enforcing "Single Latest Report" Without Partial Unique Indexes
Since Snowflake does not support partial unique indexes (`WHERE is_latest = TRUE`), wrap report insertion in a simple 2-statement step:
```sql
-- Step 1: Demote any previous report for this case
UPDATE agent_guidance_reports
SET is_latest = FALSE
WHERE case_id = :case_id AND is_latest = TRUE;

-- Step 2: Insert new report with is_latest = TRUE
INSERT INTO agent_guidance_reports (
    report_id, run_id, case_id, is_latest, recommended_priority,
    priority_rationale, executive_summary, guidance_markdown,
    evidentiary_caveats, corroborated_findings, legal_references,
    relief_options, neighborhood_context
) VALUES (
    UUID_STRING(), :run_id, :case_id, TRUE, :recommended_priority,
    :priority_rationale, :executive_summary, :guidance_markdown,
    :evidentiary_caveats, PARSE_JSON(:corroborated_findings),
    PARSE_JSON(:legal_references), PARSE_JSON(:relief_options),
    PARSE_JSON(:neighborhood_context)
);
```

### 5.2 Optimistic Concurrency Control (OCC)
Prevent paralegal edits and background agent worker callbacks from clobbering each other:
```sql
UPDATE cases
SET 
    case_status = :new_status,
    priority = :new_priority,
    priority_rationale = :new_rationale,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP()
WHERE case_id = :case_id AND version = :expected_version;
```
*Application check:* If `cursor.rowcount == 0`, return `HTTP 409 Conflict` (someone else updated the case; refresh and retry).

### 5.3 Low-Latency Performance & Warehouse Sizing
For demo responsiveness:
1. **Warehouse Size:** Use an `X-Small` standard warehouse (`WAREHOUSE_SIZE = 'XSMALL'`).
2. **Auto-Suspend Timing:** Set `AUTO_SUSPEND = 300` (5 minutes) so the warehouse stays warm and cached while judging or presenting the demo.
3. **Query Result Cache:** Repeated triage board loads hitting the same status filters will return in `< 25ms` via Snowflake's automatic query result cache.

### 5.4 Privacy & PII Boundary Inside Snowflake
Keep PII compliant within the single database:
- `CASE_MGMT.CASE_OCCUPANTS` and `cases.street_address` hold sensitive tenant PII.
- When triggering the AI agent, the web app or agent worker selects only the sanitized block-level fields:
  ```sql
  SELECT 
      case_id,
      metro_area,
      state_code,
      block_address,  -- '1300 Block St Nicholas Ave' (100-block coarsened)
      building_id,
      intake_summary_text,
      court_date,
      notice_type,
      monthly_rent_usd,
      rent_arrears_usd
  FROM cases
  WHERE case_id = :case_id;
  ```
- Tenant names, phone numbers, email addresses, and exact unit numbers are never passed into AI agent prompts or LLM embeddings.

---

## 6. Seed Data for Hackathon Demo

Pre-seeded habitability categories for the New York demo scenario (`legal_complaint_reasons`):

```sql
INSERT INTO legal_complaint_reasons (reason_code, display_name, legal_category, default_severity, unlocks_habitability_defense, description)
VALUES 
('NO_HEAT_HOT_WATER', 'Lack of Heat or Hot Water', 'implied_warranty_habitability', 'emergency', TRUE, 'NYC Admin Code § 27-2029 requires heat minimums between Oct 1 and May 31, and constant hot water.'),
('MOLD_WATER_INTRUSION', 'Severe Mold or Active Water Intrusion', 'implied_warranty_habitability', 'urgent', TRUE, 'NYC Local Law 55 of 2018 requires landlords to remediate indoor mold and water leaks.'),
('SEWAGE_PLUMBING', 'Plumbing Failure or Sewage Backup', 'implied_warranty_habitability', 'emergency', TRUE, 'Hazardous waste or lack of functional sanitary plumbing.'),
('ELECTRICAL_HAZARD', 'Exposed Wiring or Electrical Fire Danger', 'life_safety_code', 'emergency', TRUE, 'Conditions causing arcing, shock, or water dripping onto electrical boxes.'),
('RETALIATION_HARASSMENT', 'Landlord Retaliation After Code Report', 'anti_retaliation', 'urgent', FALSE, 'Actions taken by landlord within 6 months of tenant filing a 311 housing complaint.');
```

---

## 7. Next Steps for Implementation

1. **Deploy Tables:** Execute Section 3 DDL directly in your Snowflake worksheet or migration script (`scripts/setup_snowflake.sql`).
2. **Wire AI Agent:** Connect your Python agent via `snowflake-connector-python` or Snowflake Cortex Search to execute semantic matching on `MUNICIPAL_DATA.MUNICIPAL_311_COMPLAINTS`.
3. **Run Demo Flow:** 
   - Intake: Create case at `1300 Block St Nicholas Ave`.
   - Run: Trigger `agent_research_runs`.
   - Corroborate: Match 4 Class C violations (hot water / locked boiler room) while noting lack of proof for "no heat".
   - Review: Paralegal triage in the UI.
