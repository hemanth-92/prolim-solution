-- severity: error
-- description: CORE.NEWS has one row per (client_id, competitor, article_url)
SELECT client_id, competitor, article_url, COUNT(*) AS n
FROM CORE.NEWS
GROUP BY ALL
HAVING COUNT(*) > 1
