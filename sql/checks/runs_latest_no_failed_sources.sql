-- severity: warn
-- description: the latest run of each client had no failed sources
WITH latest AS (
    SELECT *
    FROM RAW.RUNS
    WHERE NOT COALESCE(dry_run, FALSE)
    QUALIFY ROW_NUMBER() OVER (PARTITION BY client_id ORDER BY started_at DESC) = 1
)
SELECT l.client_id, l.run_id, l.failed_sources,
       ARRAY_AGG(f.value:source_id::STRING) AS failed
FROM latest l, LATERAL FLATTEN(l.summary:results) f
WHERE f.value:status::STRING = 'failed'
GROUP BY l.client_id, l.run_id, l.failed_sources
