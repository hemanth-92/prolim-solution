-- severity: warn
-- description: reviews and news collected over a day ago have been AI-enriched (sf-enrich keeps up)
SELECT 'review' AS kind, client_id, competitor, COUNT(*) AS not_enriched
FROM ENRICHED.REVIEWS
WHERE NOT is_enriched AND LENGTH(TRIM(review_text)) >= 3
  AND first_seen_at < DATEADD('day', -1, CURRENT_TIMESTAMP())
GROUP BY ALL
UNION ALL
SELECT 'news', client_id, competitor, COUNT(*)
FROM ENRICHED.NEWS
WHERE NOT is_enriched AND first_seen_at < DATEADD('day', -1, CURRENT_TIMESTAMP())
GROUP BY ALL
