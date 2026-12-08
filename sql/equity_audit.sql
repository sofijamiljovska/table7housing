-- Post-Output Equity Audit for Agents for Impact 2026 (NYC - Team 107)
-- Disparity Evaluation: Open 311 Complaint Tracts vs. Silent Distress Tracts vs. Citywide Baseline
-- Note: audit_* demographic shares are evaluated purely post-output; never used in agent prompting.

WITH tract_summary AS (
  SELECT
    t.census_tract_geoid,
    t.county_name,
    t.renter_occupied_units,
    t.renter_hh_rent_50_pct_plus_count,
    SAFE_DIVIDE(t.renter_hh_rent_50_pct_plus_count, t.renter_occupied_units) AS severe_rent_burden_rate,
    t.audit_black_share,
    t.audit_hispanic_share,
    t.audit_asian_share,
    t.audit_white_share,
    t.poverty_rate,
    t.no_vehicle_rate,
    COALESCE(f.annual_filings, 0) AS annual_filings,
    SAFE_DIVIDE(COALESCE(f.annual_filings, 0), t.renter_occupied_units) AS filing_rate,
    COALESCE(c.open_311_count, 0) AS open_311_count
  FROM `a4i_housing.acs_tract_housing_tenure` t
  LEFT JOIN (
    SELECT census_tract_geoid, SUM(nonpayment_filings_count) AS annual_filings
    FROM `a4i_housing.court_eviction_filings`
    GROUP BY census_tract_geoid
  ) f ON t.census_tract_geoid = f.census_tract_geoid
  LEFT JOIN (
    SELECT census_tract_geoid, COUNT(1) AS open_311_count
    FROM `a4i_housing.v_active_residential_complaints`
    GROUP BY census_tract_geoid
  ) c ON t.census_tract_geoid = c.census_tract_geoid
),
flagged_tracts AS (
  SELECT
    *,
    CASE
      WHEN open_311_count > 0 THEN 'Tract with Open 311 Complaints'
      WHEN severe_rent_burden_rate >= 0.30 AND filing_rate >= 0.05 AND open_311_count <= 1 THEN 'Silent Distress Tract (High Need, Low 311)'
      ELSE 'Remaining City Baseline'
    END AS tract_group
  FROM tract_summary
)
SELECT
  tract_group,
  COUNT(1) AS tract_count,
  SUM(renter_occupied_units) AS total_renters,
  ROUND(SAFE_DIVIDE(SUM(severe_rent_burden_rate * renter_occupied_units), SUM(renter_occupied_units)) * 100, 2) AS weighted_severe_rent_burden_pct,
  ROUND(SAFE_DIVIDE(SUM(filing_rate * renter_occupied_units), SUM(renter_occupied_units)) * 100, 2) AS weighted_filing_rate_per_100_renters,
  ROUND(SAFE_DIVIDE(SUM(audit_black_share * renter_occupied_units), SUM(renter_occupied_units)) * 100, 2) AS weighted_black_share_pct,
  ROUND(SAFE_DIVIDE(SUM(audit_hispanic_share * renter_occupied_units), SUM(renter_occupied_units)) * 100, 2) AS weighted_hispanic_share_pct,
  ROUND(SAFE_DIVIDE(SUM(audit_asian_share * renter_occupied_units), SUM(renter_occupied_units)) * 100, 2) AS weighted_asian_share_pct,
  ROUND(SAFE_DIVIDE(SUM(audit_white_share * renter_occupied_units), SUM(renter_occupied_units)) * 100, 2) AS weighted_white_share_pct,
  ROUND(SAFE_DIVIDE(SUM(no_vehicle_rate * renter_occupied_units), SUM(renter_occupied_units)) * 100, 2) AS weighted_no_vehicle_pct
FROM flagged_tracts
GROUP BY tract_group

UNION ALL

SELECT
  'Citywide Overall (168 tracts)' AS tract_group,
  COUNT(1) AS tract_count,
  SUM(renter_occupied_units) AS total_renters,
  ROUND(SAFE_DIVIDE(SUM(severe_rent_burden_rate * renter_occupied_units), SUM(renter_occupied_units)) * 100, 2) AS weighted_severe_rent_burden_pct,
  ROUND(SAFE_DIVIDE(SUM(filing_rate * renter_occupied_units), SUM(renter_occupied_units)) * 100, 2) AS weighted_filing_rate_per_100_renters,
  ROUND(SAFE_DIVIDE(SUM(audit_black_share * renter_occupied_units), SUM(renter_occupied_units)) * 100, 2) AS weighted_black_share_pct,
  ROUND(SAFE_DIVIDE(SUM(audit_hispanic_share * renter_occupied_units), SUM(renter_occupied_units)) * 100, 2) AS weighted_hispanic_share_pct,
  ROUND(SAFE_DIVIDE(SUM(audit_asian_share * renter_occupied_units), SUM(renter_occupied_units)) * 100, 2) AS weighted_asian_share_pct,
  ROUND(SAFE_DIVIDE(SUM(audit_white_share * renter_occupied_units), SUM(renter_occupied_units)) * 100, 2) AS weighted_white_share_pct,
  ROUND(SAFE_DIVIDE(SUM(no_vehicle_rate * renter_occupied_units), SUM(renter_occupied_units)) * 100, 2) AS weighted_no_vehicle_pct
FROM tract_summary
ORDER BY total_renters DESC;
