-- severity: error
-- description: each scored version appears once in the *_AI tables (no double scoring / billing)
SELECT 'review_ai' AS tbl, client_id || '|' || source_id || '|' || review_id || '|' || content_hash AS k, COUNT(*) AS n
FROM ENRICHED.REVIEW_AI GROUP BY 1, 2 HAVING COUNT(*) > 1
UNION ALL
SELECT 'news_ai', client_id || '|' || competitor || '|' || article_url, COUNT(*)
FROM ENRICHED.NEWS_AI GROUP BY 1, 2 HAVING COUNT(*) > 1
UNION ALL
SELECT 'web_page_ai', client_id || '|' || source_id || '|' || page_url || '|' || text_hash, COUNT(*)
FROM ENRICHED.WEB_PAGE_AI GROUP BY 1, 2 HAVING COUNT(*) > 1
UNION ALL
SELECT 'weekly_summary', client_id || '|' || competitor || '|' || week_start || '|' || subject, COUNT(*)
FROM ENRICHED.WEEKLY_SUMMARY GROUP BY 1, 2 HAVING COUNT(*) > 1
