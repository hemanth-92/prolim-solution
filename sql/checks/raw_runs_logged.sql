-- severity: warn
-- description: every run in RAW.RECORDS has a row in RAW.RUNS
SELECT DISTINCT r.client_id, r.run_id
FROM RAW.RECORDS r
LEFT JOIN RAW.RUNS u ON u.run_id = r.run_id AND u.client_id = r.client_id
WHERE u.run_id IS NULL
