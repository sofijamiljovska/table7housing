-- Embeds 311 narratives for VECTOR_SEARCH. Re-run after every reload.
-- Needs the us.a4i-vertex CLOUD_RESOURCE connection (notebook, Section 13).
CREATE OR REPLACE TABLE `a4i_housing.complaints_embedded` AS
SELECT
  * EXCEPT (embedded, property_geom),
  embedded.result AS embedding
FROM (
  SELECT
    *,
    AI.EMBED(
      complaint_narrative,
      connection_id => 'us.a4i-vertex',
      endpoint => 'gemini-embedding-2'
    ) AS embedded
  FROM `a4i_housing.municipal_311_housing_complaints`
)
WHERE embedded.status = '';
