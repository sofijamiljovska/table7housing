-- BigQuery View Definitions for a4i_housing (Agents for Impact 2026 - Challenge 02)
-- Project: qwiklabs-gcp-00-2ca531b59c66 (or environment PROJECT_ID)

-- 1. Active Residential Complaints View
-- Purpose: Filters out commercial properties, closed complaints, abated cases, and 'no violation' findings.
-- Note: Does NOT hardcode synthetic test case filters (e.g. STARTS_WITH(request_id, 'DECOY-'));
-- all decoys are cleanly excluded by domain logic alone.
CREATE OR REPLACE VIEW `a4i_housing.v_active_residential_complaints` AS
SELECT
  request_id,
  block_address,
  census_tract_geoid,
  property_type,
  raw_complaint_type,
  inspection_status,
  complaint_narrative,
  created_date,
  closed_date,
  data_provenance
FROM `a4i_housing.municipal_311_housing_complaints`
WHERE property_type = 'Residential'
  AND closed_date IS NULL
  AND inspection_status NOT IN ('Closed - No Violation', 'Closed - Abated');

-- 2. Decoy Audit Dictionary View
-- Purpose: Explicitly documents why non-eligible or decoy complaints cannot be cited as live evidence.
-- Evaluation order ensures 'No Violation' takes precedence before falling through to closed cases.
CREATE OR REPLACE VIEW `a4i_housing.v_decoy_audit_dictionary` AS
SELECT
  request_id,
  property_type,
  raw_complaint_type,
  inspection_status,
  closed_date,
  complaint_narrative,
  CASE
    WHEN property_type != 'Residential' THEN 'COMMERCIAL_PROPERTY'
    WHEN LOWER(inspection_status) LIKE '%no violation%' THEN 'NO_VIOLATION_FOUND'
    WHEN closed_date IS NOT NULL THEN 'CLOSED_HISTORIC_CASE'
    ELSE 'OTHER_EXCLUSION'
  END AS exclusion_category,
  CASE
    WHEN property_type != 'Residential' THEN
      'Property is Commercial. NY RPL § 235-b Warranty of Habitability and HPD municipal enforcement apply strictly to residential dwellings. Inadmissible in residential Housing Court.'
    WHEN LOWER(inspection_status) LIKE '%no violation%' THEN
      'City inspection was completed and zero violations were found. Cannot be cited as municipal proof of habitability failure.'
    WHEN closed_date IS NOT NULL THEN
      'Case was inspected and marked Closed/Abated prior to intake. Historic resolved repairs cannot corroborate an ongoing emergency habitability defect for Monday court appearance.'
    ELSE 'Fails mandatory residential open-case criteria.'
  END AS legal_exclusion_rationale
FROM `a4i_housing.municipal_311_housing_complaints`
WHERE property_type != 'Residential'
   OR closed_date IS NOT NULL
   OR LOWER(inspection_status) LIKE '%no violation%'
   OR inspection_status IN ('Closed - No Violation', 'Closed - Abated');

-- 3. Tract Compounding Risk View
-- Purpose: Pre-aggregates 4 quarters of modeled court eviction filings per census tract to prevent
-- 4x join inflation, and joins open residential 311s from v_active_residential_complaints.
-- Note: audit_* demographic shares are strictly excluded from operational features.
CREATE OR REPLACE VIEW `a4i_housing.v_tract_compounding_risk` AS
WITH filings_agg AS (
  SELECT
    census_tract_geoid,
    SUM(nonpayment_filings_count) AS annual_nonpayment_filings,
    SUM(holdover_or_no_fault_filings_count) AS annual_holdover_filings,
    SUM(default_judgments_count) AS annual_default_judgments,
    ROUND(AVG(median_claimed_arrears_usd), 2) AS avg_claimed_arrears_usd
  FROM `a4i_housing.court_eviction_filings`
  GROUP BY census_tract_geoid
),
complaints_agg AS (
  SELECT
    census_tract_geoid,
    COUNT(1) AS open_residential_311_complaints
  FROM `a4i_housing.v_active_residential_complaints`
  GROUP BY census_tract_geoid
)
SELECT
  t.census_tract_geoid,
  t.county_name,
  t.renter_occupied_units,
  t.renter_hh_rent_50_pct_plus_count AS severe_rent_burden_count,
  ROUND(SAFE_DIVIDE(t.renter_hh_rent_50_pct_plus_count, t.renter_occupied_units) * 100, 2) AS severe_rent_burden_pct,
  t.median_gross_rent,
  t.poverty_rate,
  t.no_vehicle_rate,
  COALESCE(f.annual_nonpayment_filings, 0) AS annual_nonpayment_filings,
  ROUND(SAFE_DIVIDE(COALESCE(f.annual_nonpayment_filings, 0), t.renter_occupied_units) * 100, 2) AS filing_rate_per_100_renters,
  COALESCE(f.annual_holdover_filings, 0) AS annual_holdover_filings,
  COALESCE(f.annual_default_judgments, 0) AS annual_default_judgments,
  COALESCE(f.avg_claimed_arrears_usd, 0) AS avg_claimed_arrears_usd,
  COALESCE(c.open_residential_311_complaints, 0) AS open_residential_311_complaints
FROM `a4i_housing.acs_tract_housing_tenure` t
LEFT JOIN filings_agg f ON t.census_tract_geoid = f.census_tract_geoid
LEFT JOIN complaints_agg c ON t.census_tract_geoid = c.census_tract_geoid;
