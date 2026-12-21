-- Input: stg_orders (one row per raw row).

-- 1. Remove identical copies first, THEN keep one row per order ID.
--    Doing both rankings at once can drop every row of an order.
CREATE TABLE distinct_rows AS
SELECT DISTINCT * FROM stg_orders;

-- Prefer the app record; the rest of the order makes the choice repeatable.
CREATE TABLE ranked AS
SELECT *,
       row_number() OVER (
           PARTITION BY order_id
           ORDER BY source_system, created_at_raw, city_raw
       ) AS id_rank
FROM distinct_rows;

CREATE TABLE duplicate_audit AS
SELECT 'exact_duplicate' AS reason, *
FROM (
    -- Every raw row minus one copy of each distinct row.
    SELECT * FROM stg_orders
    EXCEPT ALL
    SELECT * FROM distinct_rows
)
UNION ALL BY NAME
SELECT 'repeated_order_id' AS reason, * EXCLUDE (id_rank)
FROM ranked
WHERE id_rank > 1;

CREATE TABLE unique_orders AS
SELECT * EXCLUDE (id_rank)
FROM ranked
WHERE id_rank = 1;

-- 2. Test orders are set aside, not forgotten.
CREATE TABLE test_audit AS SELECT * FROM unique_orders WHERE is_test;

-- 3. Refund rows are money adjustments, not orders.
CREATE TABLE refund_rows AS
SELECT order_id AS refund_id,
       regexp_replace(order_id, '-R$', '') AS original_order_id,
       -gmv AS refund_amount,
       created_at_ist AS refunded_at_ist
FROM unique_orders
WHERE NOT is_test AND order_id LIKE '%-R';

-- 4. One row per genuine order, with any refunds attached to it.
CREATE TABLE orders_clean AS
WITH refunds AS (
    SELECT original_order_id,
           sum(refund_amount) AS refund_amount,
           min(refunded_at_ist) AS first_refunded_at_ist
    FROM refund_rows
    GROUP BY original_order_id
)
SELECT o.*,
       CAST(coalesce(r.refund_amount, 0) AS DECIMAL(12, 2)) AS refund_amount,
       r.original_order_id IS NOT NULL AS has_refund,
       r.first_refunded_at_ist,
       o.status = 'DELIVERED' AS is_delivered
FROM unique_orders o
LEFT JOIN refunds r ON r.original_order_id = o.order_id
WHERE NOT o.is_test AND o.order_id NOT LIKE '%-R';

CREATE TABLE unmatched_refunds AS
SELECT * FROM refund_rows
WHERE original_order_id NOT IN (SELECT order_id FROM orders_clean);
