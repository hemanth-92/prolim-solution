-- severity: warn
-- description: every RAW record_type has a typed CORE view (review, news, app_stats, web_page, page_snapshot, site_page, trend)
SELECT record_type, COUNT(*) AS n
FROM RAW.RECORDS
WHERE record_type NOT IN ('review', 'news', 'app_stats', 'web_page', 'page_snapshot', 'site_page', 'trend')
GROUP BY record_type
