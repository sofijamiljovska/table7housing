-- Create Federal Poverty Guidelines table in BigQuery
-- Reference: US Department of Health & Human Services (HHS) Poverty Guidelines
CREATE OR REPLACE TABLE `a4i_housing.fpl_poverty_guidelines` (
  household_size INT64,
  fpl_100pct_annual INT64,
  year INT64,
  source_url STRING
);

INSERT INTO `a4i_housing.fpl_poverty_guidelines` VALUES
  (1, 15060, 2026, 'https://aspe.hhs.gov/poverty-guidelines'),
  (2, 20440, 2026, 'https://aspe.hhs.gov/poverty-guidelines'),
  (3, 25820, 2026, 'https://aspe.hhs.gov/poverty-guidelines'),
  (4, 31200, 2026, 'https://aspe.hhs.gov/poverty-guidelines'),
  (5, 36580, 2026, 'https://aspe.hhs.gov/poverty-guidelines'),
  (6, 41960, 2026, 'https://aspe.hhs.gov/poverty-guidelines'),
  (7, 47340, 2026, 'https://aspe.hhs.gov/poverty-guidelines'),
  (8, 52720, 2026, 'https://aspe.hhs.gov/poverty-guidelines');
