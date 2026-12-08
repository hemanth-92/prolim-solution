-- severity: warn
-- description: each client has data scraped in the last 36 hours
SELECT client_id, MAX(scraped_at) AS last_scraped_at
FROM RAW.RECORDS
GROUP BY client_id
HAVING MAX(scraped_at) < DATEADD('hour', -36, CURRENT_TIMESTAMP())
