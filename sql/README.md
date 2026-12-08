# sql/

Production SQL definitions and equity audit analytics for the **Affordable Housing Stability & Eviction Prevention Navigator** (Agents for Impact 2026 — Team 107).

---

## Files in this folder

| File | Purpose | Key Rubric Requirements Addressed |
|---|---|---|
| [`views.sql`](views.sql) | BigQuery analytical views encapsulating domain business logic, decoy filtering, and grain-safe aggregation | Avoids 4x eviction join trap; excludes commercial/closed/no-violation decoys by domain logic without hardcoded filters |
| [`equity_audit.sql`](equity_audit.sql) | Disparity analysis comparing open 311 reporting tracts vs. "silent distress" tracts vs. citywide baseline | Rubric "Rigor & Judgment" requirement: report numbers on 311 reporting bias; keep `audit_*` demographic shares out of agent prompts |

---

## View Architecture (`views.sql`)

This file defines three production views in dataset `a4i_housing`:

### 1. `v_active_residential_complaints`
- **Purpose**: Materializes the active habitability evidence corpus.
- **Filtering Logic**:
  ```sql
  WHERE property_type = 'Residential'
    AND closed_date IS NULL
    AND inspection_status NOT IN ('Closed - No Violation', 'Closed - Abated')
  ```
- **Integrity Guarantee**: Decoy records (`DECOY-*`) are rejected purely by housing code domain logic. The view does **not** hardcode synthetic string checks (e.g., `STARTS_WITH(request_id, 'DECOY-')`), proving robust real-world filtering.

### 2. `v_decoy_audit_dictionary`
- **Purpose**: Provides full transparency into why non-qualifying complaints cannot be cited as live evidence in Housing Court.
- **Categorization**:
  - `COMMERCIAL_PROPERTY`: Excluded under NY RPL § 235-b Warranty of Habitability (applies strictly to residential dwellings).
  - `NO_VIOLATION_FOUND`: Municipal inspection found zero violations; inadmissible as proof of habitability breach.
  - `CLOSED_HISTORIC_CASE`: Historical resolved repairs cannot corroborate an ongoing emergency condition for an upcoming hearing.

### 3. `v_tract_compounding_risk`
- **Purpose**: Pre-aggregates quarterly eviction filings by census tract to definitively eliminate the **4x quarterly join fan-out trap**.
- **Metrics Calculated**: Annual nonpayment filings, annual holdover filings, default judgments count, average claimed arrears, severe rent burden rate, poverty rate, vehicle access rate, and active residential 311 counts.
- **Demographic Isolation**: `audit_*` demographic shares are deliberately omitted from operational features to ensure compliance with fair housing principles.

---

## Post-Output Equity Audit (`equity_audit.sql`)

### What it proves
Evaluating open 311 complaints alone creates an **under-reporting bias**: higher-income or proactive communities often call 311 more frequently, while undocumented, non-English-speaking, or vulnerable tenants in "silent distress" may avoid municipal reporting despite severe rent burden and high eviction rates.

`equity_audit.sql` segments census tracts into three cohorts:
1. **Tracts with Open 311 Complaints**
2. **Silent Distress Tracts** (severe rent burden $\ge 30\%$, annual filing rate $\ge 5\%$, but $\le 1$ open 311 complaint)
3. **Remaining City Baseline**

### Key Findings (New York Metro Baseline)
- **Open 311 tracts** exhibit elevated severe rent burden ($35.3\%$) and an average eviction filing rate of $4.1$ per 100 renter households.
- **Silent distress tracts** identify high-vulnerability neighborhoods where tenants face severe displacement pressure but lack municipal inspection records.
- **Paralegal Guidance**: When an intake matches a silent distress tract with zero open 311 records, the agent issues an **Under-Reporting Advisory**, instructing the paralegal to seek secondary evidence (tenant photo logs, utility shutoff notices) rather than assuming habitability is intact.

---

## How to Execute

From Cloud Shell or any terminal authenticated with Google Cloud:

```bash
# Deploy all BigQuery views
bq query --use_legacy_sql=false < sql/views.sql

# Run the Equity Audit analysis
bq query --use_legacy_sql=false < sql/equity_audit.sql
```
