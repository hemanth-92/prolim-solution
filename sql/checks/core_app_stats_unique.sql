-- severity: error
-- description: CORE.APP_STATS has one row per (client_id, store, app_id, snapshot_date)
SELECT client_id, store, app_id, snapshot_date, COUNT(*) AS n
FROM CORE.APP_STATS
GROUP BY ALL
HAVING COUNT(*) > 1
