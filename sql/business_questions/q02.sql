-- Q2. Net GMV (GMV minus refunds) by city since launch, ranked.
-- Delivered orders placed on or after the launch date; a refund belongs to its original order.
-- Tables: fact_orders, params
SELECT rank() OVER (ORDER BY sum(f.gmv - f.refund_amount) DESC) AS rank,
       f.city,
       count(*) AS delivered_orders,
       round(sum(f.gmv), 2) AS gmv,
       round(sum(f.refund_amount), 2) AS refunds,
       round(sum(f.gmv - f.refund_amount), 2) AS net_gmv
FROM fact_orders f
CROSS JOIN params p
WHERE f.is_delivered AND f.order_date >= p.launch_date
GROUP BY f.city
ORDER BY rank;
