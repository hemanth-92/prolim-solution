-- severity: warn
-- description: weekly AI summaries are non-empty
SELECT client_id, competitor, week_start, subject, item_count
FROM ENRICHED.WEEKLY_SUMMARY
WHERE summary IS NULL OR TRIM(summary) = ''
