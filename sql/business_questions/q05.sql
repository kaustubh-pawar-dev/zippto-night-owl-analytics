-- Q5. On-time % (delivered within the promised minutes), night and day, since launch.
-- On time = delivered_minutes <= promised_minutes, over delivered orders that have both values.
-- Tables: fact_orders, params
SELECT CASE WHEN f.is_night THEN 'night' ELSE 'day' END AS segment,
       count(*) AS measured_orders,
       count(*) FILTER (WHERE f.delivered_minutes <= f.promised_minutes) AS on_time_orders,
       round(100.0 * count(*) FILTER (WHERE f.delivered_minutes <= f.promised_minutes)
             / count(*), 2) AS on_time_pct
FROM fact_orders f
CROSS JOIN params p
WHERE f.is_delivered AND f.order_date >= p.launch_date
  AND f.delivered_minutes IS NOT NULL AND f.promised_minutes IS NOT NULL
GROUP BY f.is_night
ORDER BY f.is_night DESC;
