-- Q9. Refund rate (refunded GMV as % of GMV), night and day, since launch.
-- Delivered orders; a refund is counted in the segment of its original order.
-- Tables: fact_orders, params
SELECT CASE WHEN f.is_night THEN 'night' ELSE 'day' END AS segment,
       round(sum(f.gmv), 2) AS gmv,
       round(sum(f.refund_amount), 2) AS refunded_gmv,
       round(100.0 * sum(f.refund_amount) / sum(f.gmv), 2) AS refund_rate_pct
FROM fact_orders f
CROSS JOIN params p
WHERE f.is_delivered AND f.order_date >= p.launch_date
GROUP BY f.is_night
ORDER BY f.is_night DESC;
