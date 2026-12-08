-- severity: warn
-- description: each client has an AI market brief from the last 8 days and every SWOT parsed as JSON
SELECT 'stale_brief' AS issue, client_id, TO_VARCHAR(MAX(generated_at)) AS detail
FROM MART.MARKET_BRIEF
GROUP BY client_id
HAVING MAX(generated_at) < DATEADD('day', -8, CURRENT_TIMESTAMP())
UNION ALL
SELECT 'unparsed_swot', client_id, competitor
FROM MART.LATEST_SWOT
WHERE swot IS NULL OR swot:strengths IS NULL
