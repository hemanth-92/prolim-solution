-- severity: warn
-- description: news articles have a title and a publish date that is not in the future
SELECT client_id, competitor, article_url, title, published_at
FROM CORE.NEWS
WHERE title IS NULL OR TRIM(title) = ''
   OR published_at IS NULL
   OR published_at > DATEADD('day', 1, CURRENT_TIMESTAMP())
