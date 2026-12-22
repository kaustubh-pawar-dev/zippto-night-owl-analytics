-- Q4. Average order value (GMV) of night and of day orders since launch.
-- AOV = GMV / delivered orders, before discounts and refunds.
-- Tables: fact_orders, params
SELECT CASE WHEN f.is_night THEN 'night' ELSE 'day' END AS segment,
       count(*) AS delivered_orders,
       round(avg(f.gmv), 2) AS aov
FROM fact_orders f
CROSS JOIN params p
WHERE f.is_delivered AND f.order_date >= p.launch_date
GROUP BY f.is_night
ORDER BY f.is_night DESC;
