-- Q7. Which city has the most negative contribution margin per night order?
-- Same margin as Q6 (cost sheet formula), with each city's own night store cost.
-- Tables: fact_orders, dim_rider_cost, fact_store_night, cost_params, params
WITH night AS (
    SELECT f.city,
           count(*) AS night_orders,
           sum(p.goods_margin * CAST(f.gmv - f.discount AS DOUBLE)
               + CAST(f.delivery_fee AS DOUBLE)
               - CAST(r.rider_cost AS DOUBLE) - p.packaging_cost) AS cm
    FROM fact_orders f
    JOIN dim_rider_cost r USING (order_hour)
    CROSS JOIN cost_params p
    CROSS JOIN params l
    WHERE f.is_delivered AND f.is_night AND f.order_date >= l.launch_date
    GROUP BY f.city
),
store AS (
    SELECT city, sum(store_cost) AS store_cost FROM fact_store_night GROUP BY city
)
SELECT rank() OVER (ORDER BY (n.cm - s.store_cost) / n.night_orders) AS rank,
       n.city,
       n.night_orders,
       round(n.cm, 2) AS cm_before_store_cost,
       round(s.store_cost, 2) AS night_store_cost,
       round((n.cm - s.store_cost) / n.night_orders, 2) AS cm_per_night_order
FROM night n
JOIN store s USING (city)
ORDER BY rank;
