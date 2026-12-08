-- severity: warn
-- description: search-interest values are non-negative and refreshed within 10 days (weekly source)
SELECT client_id, competitor, MAX(scraped_at) AS last_scraped, MIN(interest) AS min_interest
FROM CORE.TRENDS
GROUP BY ALL
HAVING MIN(interest) < 0 OR MAX(scraped_at) < DATEADD('day', -10, CURRENT_TIMESTAMP())
