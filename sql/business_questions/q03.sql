-- Q3. Share of orders since launch that are night orders (%).
-- Delivered orders only; night = 00:00 to before 04:00 IST.
-- Tables: fact_orders, params
SELECT count(*) FILTER (WHERE f.is_night) AS night_orders,
       count(*) AS all_orders,
       round(100.0 * count(*) FILTER (WHERE f.is_night) / count(*), 2) AS night_share_pct
FROM fact_orders f
CROSS JOIN params p
WHERE f.is_delivered AND f.order_date >= p.launch_date;
