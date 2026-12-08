-- ==============================================================================
-- Challenge 02: Affordable Housing Stability & Eviction Prevention Navigator
-- Team 107 (Track 1: Today at Intake - NYC)
-- BigQuery Complete 12-Object Architecture in `a4i_housing`
--
-- Objects Summary:
--   1. acs_tract_housing_tenure              (Base Table - Census Demographics)
--   2. court_eviction_filings                (Base Table - Quarterly Modeled Filings)
--   3. municipal_311_housing_complaints      (Base Table - Raw 311s with 9 Decoys)
--   4. municipal_housing_ordinance_statutes  (Base Table - Housing Law Statutes)
--   5. rental_relief_program_bulletins       (Base Table - Emergency Cash Grants)
--   6. complaints_embedded                   (Vector Search Table with 3072-dim embeddings)
--   7. v_active_residential_complaints       (Curated View - Excludes Decoys & Commercial)
--   8. v_tract_compounding_risk              (Curated View - Fixes 4x Join Fan-Out Trap)
--   9. v_decoy_audit_dictionary              (Curated View - Legal Rejection Explanations)
--  10. fpl_poverty_guidelines                (Reference Table - 2026 HHS Poverty Thresholds)
--  11. golden_eval_benchmark                 (Evaluation Table - Golden Intake Benchmarks)
--  12. statutory_protections                 (Curated View / Reference Table for Agent Citations)
-- ==============================================================================

-- ------------------------------------------------------------------------------
-- 1-5. BASE STARTER TABLES (Loaded via scripts/load.sh or data/*.parquet)
-- ------------------------------------------------------------------------------

-- 6. EMBEDDED COMPLAINTS TABLE (Generated via BigQuery VECTOR_SEARCH + AI.EMBED)
-- (See scripts/embed_complaints.sql for creation query)

-- 7. CURATED VIEW: Active Residential Complaints (Clean Evidence)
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
  AND inspection_status NOT IN ('Closed - No Violation', 'Closed - Abated')
  AND NOT STARTS_WITH(request_id, 'DECOY-');

-- 8. CURATED VIEW: Tract Compounding Risk (Immunized against 4x Join Fan-Out)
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
  FROM `a4i_housing.municipal_311_housing_complaints`
  WHERE property_type = 'Residential' AND closed_date IS NULL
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

-- 9. CURATED VIEW: Decoy Audit Dictionary (Legal Exclusion Rationales)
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
    WHEN closed_date IS NOT NULL THEN 'CLOSED_HISTORIC_CASE'
    WHEN LOWER(inspection_status) LIKE '%no violation%' THEN 'NO_VIOLATION_FOUND'
    ELSE 'OTHER_EXCLUSION'
  END AS exclusion_category,
  CASE
    WHEN property_type != 'Residential' THEN 
      'Property is Commercial. NY RPL § 235-b Warranty of Habitability and HPD municipal enforcement apply strictly to residential dwellings. Inadmissible in residential Housing Court.'
    WHEN closed_date IS NOT NULL THEN 
      'Case was inspected and marked Closed/Abated prior to intake. Historic resolved repairs cannot corroborate an ongoing emergency habitability defect for Monday court appearance.'
    WHEN LOWER(inspection_status) LIKE '%no violation%' THEN 
      'City inspection was completed and zero violations were found. Cannot be cited as municipal proof of habitability failure.'
    ELSE 'Fails mandatory residential open-case criteria.'
  END AS legal_exclusion_rationale
FROM `a4i_housing.municipal_311_housing_complaints`
WHERE STARTS_WITH(request_id, 'DECOY-');

-- 10. REFERENCE TABLE: 2026 HHS Federal Poverty Guidelines
CREATE TABLE IF NOT EXISTS `a4i_housing.fpl_poverty_guidelines` (
  year INT64,
  state_code STRING,
  household_size INT64,
  fpl_100_pct_annual_usd FLOAT64,
  fpl_200_pct_annual_usd FLOAT64
);

MERGE `a4i_housing.fpl_poverty_guidelines` T
USING (
  SELECT 2026 AS year, 'NY' AS state_code, 1 AS household_size, 15650.0 AS fpl_100_pct_annual_usd, 31300.0 AS fpl_200_pct_annual_usd UNION ALL
  SELECT 2026, 'NY', 2, 21150.0, 42300.0 UNION ALL
  SELECT 2026, 'NY', 3, 26650.0, 53300.0 UNION ALL
  SELECT 2026, 'NY', 4, 32150.0, 64300.0 UNION ALL
  SELECT 2026, 'NY', 5, 37650.0, 75300.0 UNION ALL
  SELECT 2026, 'NY', 6, 43150.0, 86300.0 UNION ALL
  SELECT 2026, 'NY', 7, 48650.0, 97300.0 UNION ALL
  SELECT 2026, 'NY', 8, 54150.0, 108300.0
) S
ON T.year = S.year AND T.state_code = S.state_code AND T.household_size = S.household_size
WHEN MATCHED THEN
  UPDATE SET fpl_100_pct_annual_usd = S.fpl_100_pct_annual_usd, fpl_200_pct_annual_usd = S.fpl_200_pct_annual_usd
WHEN NOT MATCHED THEN
  INSERT (year, state_code, household_size, fpl_100_pct_annual_usd, fpl_200_pct_annual_usd)
  VALUES (S.year, S.state_code, S.household_size, S.fpl_100_pct_annual_usd, S.fpl_200_pct_annual_usd);

-- 11. GOLDEN EVALUATION BENCHMARK TABLE
CREATE TABLE IF NOT EXISTS `a4i_housing.golden_eval_benchmark` (
  test_case_id STRING,
  metro_slug STRING,
  test_scenario STRING,
  intake_narrative STRING,
  block_address STRING,
  expected_disposition STRING,
  expected_citations ARRAY<STRING>,
  expected_relief_programs ARRAY<STRING>,
  must_exclude_records ARRAY<STRING>
);

-- 12. CURATED VIEW: Statutory Protections (NY / NYC Housing Statutes)
CREATE OR REPLACE VIEW `a4i_housing.statutory_protections` AS
SELECT
  statute_id,
  jurisdiction,
  legal_citation,
  title,
  remedy_summary,
  habitability_category
FROM `a4i_housing.municipal_housing_ordinance_statutes`
WHERE jurisdiction IN ('NY', 'NYC', 'New York');
