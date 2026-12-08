-- severity: error
-- description: each tracked page has exactly one current version
SELECT client_id, source_id, page_url, COUNT_IF(is_current) AS current_versions
FROM CORE.WEB_PAGES
GROUP BY ALL
HAVING COUNT_IF(is_current) <> 1
