-- severity: error
-- description: AI sentiment labels are from the known set and every topic is in the client's taxonomy
SELECT 'review_sentiment' AS issue, review_id AS k, sentiment AS value
FROM ENRICHED.REVIEWS
WHERE is_enriched AND sentiment NOT IN ('positive', 'negative', 'neutral', 'mixed', 'unknown')
UNION ALL
SELECT 'news_sentiment', article_url, sentiment
FROM ENRICHED.NEWS
WHERE is_enriched AND sentiment NOT IN ('positive', 'negative', 'neutral', 'mixed', 'unknown')
UNION ALL
SELECT 'review_topic', t.review_id, t.topic
FROM ENRICHED.REVIEW_TOPICS t
JOIN ENRICHED.CLIENT_TAXONOMY x
  ON x.client_id = t.client_id AND x.record_type = 'review' AND x.kind = 'topics'
WHERE NOT ARRAY_CONTAINS(t.topic::VARIANT, x.labels)
