-- Vector Search Verification & Decoy Filtration Test Query
-- Demonstrates raw semantic search vs. relational eligibility filter in BigQuery.

-- 1. Raw Semantic Search (Exposes planted decoys ranking near top due to text similarity)
SELECT
  'Raw Vector Search (No Filter)' AS test_mode,
  base.request_id,
  base.block_address,
  base.property_type,
  base.inspection_status,
  base.closed_date,
  ROUND(1 - distance, 4) AS similarity,
  SUBSTR(base.complaint_narrative, 1, 90) AS narrative_snippet
FROM VECTOR_SEARCH(
  TABLE `a4i_housing.complaints_embedded`,
  'embedding',
  (SELECT AI.EMBED('no hot water and freezing cold apartment radiators not working',
                   connection_id => 'us.a4i-vertex',
                   endpoint => 'gemini-embedding-2').result AS query_vec),
  query_column_to_search => 'query_vec',
  top_k => 5,
  distance_type => 'COSINE',
  options => '{"use_brute_force":true}'
)
ORDER BY similarity DESC;

-- 2. Filtered Semantic Search (Excludes Commercial, Closed, and No-Violation records)
-- Correctly isolates active residential violations on target block
SELECT
  'Filtered Vector Search (Target Block)' AS test_mode,
  base.request_id,
  base.block_address,
  base.property_type,
  base.inspection_status,
  base.closed_date,
  ROUND(1 - distance, 4) AS similarity,
  SUBSTR(base.complaint_narrative, 1, 90) AS narrative_snippet
FROM VECTOR_SEARCH(
  TABLE `a4i_housing.complaints_embedded`,
  'embedding',
  (SELECT AI.EMBED('no hot water and freezing cold apartment radiators not working',
                   connection_id => 'us.a4i-vertex',
                   endpoint => 'gemini-embedding-2').result AS query_vec),
  query_column_to_search => 'query_vec',
  top_k => -1,
  distance_type => 'COSINE',
  options => '{"use_brute_force":true}'
)
WHERE base.property_type = 'Residential'
  AND base.closed_date IS NULL
  AND base.inspection_status NOT IN ('Closed - No Violation', 'Closed - Abated')
  AND base.block_address LIKE '%1300 Block St Nicholas%'
ORDER BY similarity DESC;
