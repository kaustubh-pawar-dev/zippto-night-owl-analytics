-- Q8. Night repeat rate: of customers with a night order since launch, % with 2 or more.
-- Delivered night orders only.
-- Tables: fact_orders, params
WITH per_customer AS (
    SELECT f.customer_id, count(*) AS night_orders
    FROM fact_orders f
    CROSS JOIN params p
    WHERE f.is_delivered AND f.is_night AND f.order_date >= p.launch_date
    GROUP BY f.customer_id
)
SELECT count(*) AS night_customers,
       count(*) FILTER (WHERE night_orders >= 2) AS repeat_customers,
       round(100.0 * count(*) FILTER (WHERE night_orders >= 2) / count(*), 2) AS night_repeat_pct
FROM per_customer;
