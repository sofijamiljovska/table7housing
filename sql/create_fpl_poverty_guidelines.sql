-- Create Federal Poverty Guidelines table in BigQuery
-- Reference: US Department of Health & Human Services (HHS) Poverty Guidelines
CREATE OR REPLACE TABLE `a4i_housing.fpl_poverty_guidelines` (
  household_size INT64,
  fpl_100pct_annual INT64,
  year INT64,
  source_url STRING
);

INSERT INTO `a4i_housing.fpl_poverty_guidelines` VALUES
  (1, 15960, 2026, 'https://aspe.hhs.gov/poverty-guidelines'),
  (2, 21640, 2026, 'https://aspe.hhs.gov/poverty-guidelines'),
  (3, 27320, 2026, 'https://aspe.hhs.gov/poverty-guidelines'),
  (4, 33000, 2026, 'https://aspe.hhs.gov/poverty-guidelines'),
  (5, 38680, 2026, 'https://aspe.hhs.gov/poverty-guidelines'),
  (6, 44360, 2026, 'https://aspe.hhs.gov/poverty-guidelines'),
  (7, 50040, 2026, 'https://aspe.hhs.gov/poverty-guidelines'),
  (8, 55720, 2026, 'https://aspe.hhs.gov/poverty-guidelines');
