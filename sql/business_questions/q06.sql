-- Q6. Contribution margin per order, night and day, since launch.
-- Net revenue = goods margin x (GMV - discount) + delivery fee   (cost sheet formula)
-- CM = net revenue - rider cost (IST hour) - packaging; night also bears the full night
-- store cost of every night-enabled store on every night since launch, including nights
-- with no orders. cm_after_refunds_per_order also removes the margin on refunded goods.
-- Tables: fact_orders, dim_rider_cost, fact_store_night, cost_params, params
WITH orders AS (
    SELECT f.is_night,
           p.goods_margin * CAST(f.gmv - f.discount AS DOUBLE)
             + CAST(f.delivery_fee AS DOUBLE)
             - CAST(r.rider_cost AS DOUBLE) - p.packaging_cost AS cm,
           p.goods_margin * CAST(f.refund_amount AS DOUBLE) AS refund_margin_lost
    FROM fact_orders f
    JOIN dim_rider_cost r USING (order_hour)
    CROSS JOIN cost_params p
    CROSS JOIN params l
    WHERE f.is_delivered AND f.order_date >= l.launch_date
),
store AS (
    SELECT sum(store_cost) AS night_store_cost FROM fact_store_night
)
SELECT CASE WHEN o.is_night THEN 'night' ELSE 'day' END AS segment,
       count(*) AS delivered_orders,
       round(sum(o.cm), 2) AS cm_before_store_cost,
       round(CASE WHEN o.is_night THEN s.night_store_cost ELSE 0 END, 2) AS night_store_cost,
       round((sum(o.cm) - CASE WHEN o.is_night THEN s.night_store_cost ELSE 0 END)
             / count(*), 2) AS cm_per_order,
       round((sum(o.cm) - sum(o.refund_margin_lost)
              - CASE WHEN o.is_night THEN s.night_store_cost ELSE 0 END)
             / count(*), 2) AS cm_after_refunds_per_order
FROM orders o
CROSS JOIN store s
GROUP BY o.is_night, s.night_store_cost
ORDER BY o.is_night DESC;
