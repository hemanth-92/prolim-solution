-- severity: error
-- description: reviews have a 1-5 rating and a parsed review timestamp not in the future
SELECT client_id, source_id, review_id, rating, reviewed_at
FROM CORE.REVIEWS
WHERE rating IS NULL OR rating NOT BETWEEN 1 AND 5
   OR reviewed_at IS NULL
   OR reviewed_at > DATEADD('hour', 1, CURRENT_TIMESTAMP())
