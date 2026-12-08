-- severity: error
-- description: every RAW record maps to exactly one CORE.RECORD_VERSIONS row (no rows lost by de-duplication)
SELECT 'raw_keys_missing' AS issue, COUNT(*) AS n
FROM (SELECT DISTINCT client_id, source_id, record_key, content_hash FROM RAW.RECORDS) r
LEFT JOIN CORE.RECORD_VERSIONS v USING (client_id, source_id, record_key, content_hash)
WHERE v.client_id IS NULL
HAVING COUNT(*) > 0
UNION ALL
SELECT 'times_seen_mismatch', ABS((SELECT COUNT(*) FROM RAW.RECORDS) - (SELECT SUM(times_seen) FROM CORE.RECORD_VERSIONS))
HAVING ABS((SELECT COUNT(*) FROM RAW.RECORDS) - (SELECT SUM(times_seen) FROM CORE.RECORD_VERSIONS)) > 0
