-- Q10. How many duplicate order rows did you remove?
-- Rows removed = raw rows minus unique order IDs. Identical copies and repeated IDs
-- (same order logged by both systems, or with a different city spelling) are both counted.
-- Tables: raw_orders
SELECT (SELECT count(*) FROM raw_orders)
       - (SELECT count(DISTINCT order_id) FROM raw_orders) AS duplicate_rows_removed,
       (SELECT count(*) FROM raw_orders)
       - (SELECT count(*) FROM (SELECT DISTINCT * FROM raw_orders)) AS exact_duplicate_rows,
       (SELECT count(*) FROM (SELECT DISTINCT * FROM raw_orders))
       - (SELECT count(DISTINCT order_id) FROM raw_orders) AS repeated_order_id_rows;
