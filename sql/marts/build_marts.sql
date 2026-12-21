-- Inputs: orders_clean, customers, stores, riders, assignments, rider_costs, params
CREATE TABLE dim_customers AS
SELECT c.customer_id,
       c.city,
       CAST(c.signup_date AS DATE) AS signup_date,
       a.experiment_group,
       CAST(a.assigned_at AS DATE) AS assigned_date
FROM customers c
LEFT JOIN assignments a USING (customer_id);

CREATE TABLE dim_stores AS
SELECT store_id, city, lower(night_enabled) = 'true' AS night_enabled
FROM stores;

CREATE TABLE dim_riders AS
SELECT rider_id, city FROM riders;

CREATE TABLE dim_rider_cost AS
SELECT CAST(hour AS INTEGER) AS order_hour,
       CAST(rider_cost_per_order AS DECIMAL(12, 2)) AS rider_cost
FROM rider_costs;

CREATE TABLE fact_orders AS
SELECT o.order_id, o.customer_id, o.store_id, o.rider_id, o.city,
       o.created_at_utc, o.created_at_ist, o.order_date, o.order_hour,
       o.weekday, o.week_start, o.hour_band, o.is_night, o.store_night_id,
       o.status, o.is_delivered, o.gmv, o.discount, o.delivery_fee,
       o.refund_amount, o.has_refund, o.promo_code,
       o.promised_minutes, o.delivered_minutes,
       c.experiment_group,
       s.night_enabled AS store_night_enabled,
       CASE WHEN o.order_date < p.launch_date THEN 'pre_launch'
            ELSE 'post_launch' END AS period,
       CASE WHEN o.order_date >= p.launch_date
            THEN date_diff('day', p.launch_date, o.order_date) // 7 + 1
       END AS experiment_week
FROM orders_clean o
CROSS JOIN params p
LEFT JOIN dim_customers c USING (customer_id)
LEFT JOIN dim_stores s USING (store_id);
