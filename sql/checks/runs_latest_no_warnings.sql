-- severity: warn
-- description: no source in the latest run was skipped, empty or far below its usual volume
WITH latest AS (
    SELECT *
    FROM RAW.RUNS
    WHERE NOT COALESCE(dry_run, FALSE)
    QUALIFY ROW_NUMBER() OVER (PARTITION BY client_id ORDER BY started_at DESC) = 1
)
SELECT l.client_id, f.value:source_id::STRING AS source_id, f.value:warning::STRING AS warning
FROM latest l, LATERAL FLATTEN(l.summary:results) f
WHERE f.value:warning::STRING IS NOT NULL
