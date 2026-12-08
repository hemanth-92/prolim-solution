-- severity: error
-- description: share of voice and share of search each sum to 100% per client per week and period
SELECT 'weekly' AS grain, client_id, TO_VARCHAR(week_start) AS period,
       SUM(share_of_voice) AS sov, SUM(share_of_search) AS sos
FROM MART.COMPETITOR_WEEKLY
GROUP BY ALL
HAVING (SUM(news_articles) > 0 AND ABS(SUM(share_of_voice) - 1) > 0.001)
    OR (COUNT(share_of_search) > 0 AND ABS(SUM(share_of_search) - 1) > 0.001)
UNION ALL
SELECT 'position', client_id, period, SUM(share_of_voice), SUM(share_of_search)
FROM MART.COMPETITOR_POSITION
GROUP BY ALL
HAVING (SUM(news_articles) > 0 AND ABS(SUM(share_of_voice) - 1) > 0.001)
    OR (COUNT(share_of_search) > 0 AND ABS(SUM(share_of_search) - 1) > 0.001)
