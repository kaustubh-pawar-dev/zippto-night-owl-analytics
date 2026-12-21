-- Inputs: fact_order_economics, dim_stores, store_params
-- 1. Every night-enabled store on every night since launch, orders or not.
CREATE TABLE store_night_calendar AS
WITH bounds AS (
    SELECT min(order_date) FILTER (WHERE is_night) AS first_night,
           max(order_date) AS last_date
    FROM fact_order_economics
),
nights AS (
    SELECT CAST(unnest(generate_series(first_night, last_date, INTERVAL 1 DAY))
                AS DATE) AS night_date
    FROM bounds
)
SELECT s.store_id || '_' || CAST(n.night_date AS VARCHAR) AS store_night_id,
       s.store_id, s.city, n.night_date
FROM dim_stores s
CROSS JOIN nights n
WHERE s.night_enabled;

-- 2. One row per store-night, with its full fixed cost.
CREATE TABLE fact_store_night AS
WITH delivered AS (
    SELECT store_night_id,
           count(*) AS orders,
           sum(contribution_margin) AS cm_before_store_cost
    FROM fact_order_economics
    WHERE is_night AND is_delivered
    GROUP BY store_night_id
)
SELECT c.*,
       CAST(date_trunc('week', c.night_date) AS DATE) AS week_start,
       coalesce(d.orders, 0) AS orders,
       coalesce(d.cm_before_store_cost, 0) AS cm_before_store_cost,
       p.night_store_cost AS store_cost,
       coalesce(d.cm_before_store_cost, 0) - p.night_store_cost AS fully_loaded_cm
FROM store_night_calendar c
CROSS JOIN store_params p
LEFT JOIN delivered d USING (store_night_id);

-- 3. Share each night's cost equally among its delivered orders.
CREATE TABLE fact_night_order_allocation AS
SELECT o.order_id, o.store_night_id,
       s.store_cost / s.orders AS allocated_store_cost,
       o.contribution_margin - s.store_cost / s.orders AS fully_loaded_cm
FROM fact_order_economics o
JOIN fact_store_night s USING (store_night_id)
WHERE o.is_night AND o.is_delivered;
