-- severity: error
-- description: CORE.REVIEWS has one row per (client_id, source_id, review_id)
SELECT client_id, source_id, review_id, COUNT(*) AS n
FROM CORE.REVIEWS
GROUP BY ALL
HAVING COUNT(*) > 1
