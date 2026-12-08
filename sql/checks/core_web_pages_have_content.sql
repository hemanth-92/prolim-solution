-- severity: warn
-- description: current web page versions captured real content (>= 200 chars; less usually means a JS-rendered page)
SELECT client_id, competitor, page_url, page_title, text_length
FROM CORE.WEB_PAGES
WHERE is_current AND COALESCE(text_length, 0) < 200
