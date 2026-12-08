-- severity: error
-- description: app ratings are within 0-5 and the star histogram matches ratings_count (within 0.1%)
SELECT client_id, store, app_id, snapshot_date, rating, ratings_count,
       stars_1 + stars_2 + stars_3 + stars_4 + stars_5 AS histogram_total
FROM CORE.APP_STATS
WHERE rating NOT BETWEEN 0 AND 5
   OR ratings_count < 0
   OR ABS(ratings_count - (stars_1 + stars_2 + stars_3 + stars_4 + stars_5))
      > GREATEST(10, 0.001 * ratings_count)
