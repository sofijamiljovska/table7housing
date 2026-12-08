# Data Insights & Empirical Findings from the Notebook

These findings come directly from analyzing `notebooks/c_housing_01_load_explore.ipynb` and are tailored specifically for **New York City** and **Team 107**. Use these exact data points, metrics, and arguments in your **Pitch Deck** and **3-Minute Video**.

---

## 1. Why NYC? The Scale of the Crisis (Section 3)

| Metric | New York City | Comparison with Other Metros |
|---|---:|---|
| **Census Tracts** | **168 tracts** | 4x larger than SF, Chicago, Austin (42 tracts each) |
| **Renter Households** | **437,111 units** | Massive renter density |
| **Severe Rent Burden (50%+ income on rent)** | **25.2%** | Over 1 in 4 families are one unexpected bill away from court |
| **Annual Modeled Eviction Filings** | **45,471 filings** | Nearly **7x Chicago** (6,563) and **19x San Francisco** (2,359) |
| **Open Residential 311 Complaints** | **165 complaints** | Real active municipal habitability files |
| **Planted Decoy Traps** | **9 decoys** | 3 Commercial, 3 Closed-Abated, 3 Closed-No Violation |

**Key Takeaway for Deck/Video:** NYC faces an overwhelming volume problem (45,000+ filings). Legal-aid clinics have minutes per intake, making automated corroboration of building records essential.

---

## 2. Why Keyword Search Fails & Why Vector Search + Filter Wins (Section 2)

A naive SQL keyword search (`LIKE '%no heat%' OR LIKE '%mold%'`) fails in **both directions simultaneously**:

1. **False Negatives (Missed Emergencies):**
   - Citizens and inspectors don't say "no heat" or "mold".
   - They write: *"radiators stone cold since Tuesday"*, *"boiler shutdown"*, *"water intrusion onto breaker panel"*, *"plumbing overflowing"*.
   - **Vector Search (`AI.EMBED` + `gemini-embedding-2`)** captures semantic intent regardless of phrasing.

2. **False Positives (Planted Traps):**
   - Keyword search happily retrieves:
     - Commercial warehouses: *"commercial warehouse heater off, zero residential tenants"* (`DECOY-*`).
     - Already repaired units: *"black mold ... remediation completed, closed - abated"* (`DECOY-*`).
     - Clear inspections: *"proactive inspection: no mold, no leaks, zero habitability defects found"* (`DECOY-*`).
   - **Our Relational Post-Filter:** Enforces `property_type = 'Residential' AND closed_date IS NULL`, successfully excluding all 9 decoys while keeping genuine open residential hazards.

---

## 3. The 4x Fan-Out Trap (Section 5)

- **The Bug:** `court_eviction_filings` contains **4 quarters** per tract (`2025-Q3`, `2025-Q4`, `2026-Q1`, `2026-Q2`).
- **The Trap:** Joining directly to 311 complaints or tracts without aggregation multiplies every 311 complaint by **4 times**, reporting massively inflated hazard counts on stage.
- **Our Fix:** A fan-out-safe Common Table Expression (CTE) pre-aggregating quarterly filings by `census_tract_geoid` before any join.

---

## 4. Relief Gating: Why Habitability Corroboration is Critical (Section 7)

NYC has **4 emergency rental relief programs**:
- **2 General Arrears Funds** (`requires_open_habitability_case = FALSE`): Gated on Area Median Income (AMI) and rent debt.
- **2 Habitability-Contingent Funds** (`requires_open_habitability_case = TRUE`): Code-enforcement repair revolving funds and tenant defense grants.
- **Impact:** Corroborating an active, open 311 habitability violation **doubles the emergency funding options** available to a family facing Monday eviction.

---

## 5. The "Silent Distress" Discovery & Equity Audit (Section 11)

- **The Responsible AI Rule:** Demographic columns (`audit_black_share`, `audit_hispanic_share`, etc.) are **NEVER** used in risk scores, search queries, or LLM prompts.
- **The 311 Under-Reporting Trap:** 311 call volume does **not** equal actual defect prevalence. Tenants in low-income or immigrant communities frequently do not call 311 because they fear:
  - Landlord retaliation or immediate lease termination
  - Immigration enforcement concerns
  - Language and digital barriers
- **The Finding:** Several NYC tracts exhibit severe rent burden (>30-50%) and high eviction filing volume, yet have **<=1 open 311 complaint**.
- **Actionable Equity Remedy:** Our system flags these "silent distress" tracts so legal-aid teams can:
  1. Route tenants to funds where `requires_open_habitability_case = FALSE`.
  2. Deploy proactive mobile intake and bilingual outreach before filings turn into default judgments.

---

## 6. PII Privacy Floor (Section 6)

- Municipal 311 logs frequently contain self-disclosed citizen names, phone numbers, license plates, and unit numbers.
- The pipeline verifies idempotent regex scrubbing (`[REDACTED NAME]`, `[REDACTED PLATE]`, `[REDACTED UNIT]`) and coarsens locations to the 100-block level (`1300 Block St Nicholas Ave`) before embedding.
- Evidentiary boundary: Proves neighborhood/building conditions, not individual apartment leases.
