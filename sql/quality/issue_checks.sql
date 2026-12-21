-- Detection only: nothing is changed. Counts are on RAW rows unless the rule says otherwise.
WITH distinct_orders AS (
    SELECT DISTINCT * FROM orders
),
typed AS (
    SELECT *,
           TRY_CAST(gmv AS DOUBLE)               AS gmv_n,
           TRY_CAST(discount AS DOUBLE)          AS discount_n,
           TRY_CAST(delivery_fee AS DOUBLE)      AS fee_n,
           TRY_CAST(delivered_minutes AS DOUBLE) AS minutes_n,
           lower(is_test) = 'true'               AS test_flag
    FROM orders
),
originals AS (
    SELECT order_id, max(gmv_n) AS gmv_n
    FROM typed
    WHERE order_id NOT LIKE '%-R'
    GROUP BY order_id
),
refunds AS (
    SELECT t.order_id, t.gmv_n AS refund_gmv, o.order_id AS original_id, o.gmv_n AS original_gmv
    FROM typed t
    LEFT JOIN originals o ON o.order_id = regexp_replace(t.order_id, '-R$', '')
    WHERE t.order_id LIKE '%-R'
)

SELECT 'DQ01' AS check_id, 'duplicates' AS category, 'Exact duplicate order rows' AS issue,
       'All columns identical; extra copies counted' AS detection_rule,
       (SELECT count(*) FROM orders) - (SELECT count(*) FROM distinct_orders) AS rows_affected
UNION ALL
SELECT 'DQ02', 'duplicates', 'Order ID repeated by non-identical rows',
       'Distinct rows minus distinct order IDs',
       (SELECT count(*) - count(DISTINCT order_id) FROM distinct_orders)
UNION ALL
SELECT 'DQ03', 'duplicates', 'Order IDs with conflicting business values',
       'Same ID but customer, store, rider, status, money, minutes or test flag differ',
       (SELECT count(*) FROM (
            SELECT order_id FROM (
                SELECT DISTINCT order_id, customer_id, store_id, rider_id, status, gmv,
                       discount, delivery_fee, delivered_minutes, is_test
                FROM orders)
            GROUP BY order_id HAVING count(*) > 1))
UNION ALL
SELECT 'DQ04', 'city', 'City spelled differently from the store reference',
       'City value not exactly equal to any stores.city',
       (SELECT count(*) FROM orders WHERE city NOT IN (SELECT city FROM stores))
UNION ALL
SELECT 'DQ05', 'time', 'Timestamp without timezone marker', 'created_at does not end in Z',
       (SELECT count(*) FROM orders WHERE created_at NOT LIKE '%Z')
UNION ALL
SELECT 'DQ06', 'time', 'Unreadable timestamp', 'TRY_CAST of the first 19 characters fails',
       (SELECT count(*) FROM orders
        WHERE TRY_CAST(replace(left(created_at, 19), 'T', ' ') AS TIMESTAMP) IS NULL)
UNION ALL
SELECT 'DQ07', 'refunds', 'Refund rows', 'Order ID ends in -R',
       (SELECT count(*) FROM refunds)
UNION ALL
SELECT 'DQ08', 'refunds', 'Refund with no original order', 'No order matches the ID without -R',
       (SELECT count(*) FROM refunds WHERE original_id IS NULL)
UNION ALL
SELECT 'DQ09', 'refunds', 'Refund larger than the original order', 'Absolute refund GMV above original GMV',
       (SELECT count(*) FROM refunds WHERE -refund_gmv > original_gmv + 0.005)
UNION ALL
SELECT 'DQ10', 'refunds', 'Refund status, ID and sign disagree',
       'REFUNDED status, -R suffix and negative GMV do not all agree',
       (SELECT count(*) FROM typed
        WHERE NOT ((status = 'REFUNDED') = (order_id LIKE '%-R')
               AND (order_id LIKE '%-R') = (gmv_n < 0)))
UNION ALL
SELECT 'DQ11', 'test', 'Test order rows', 'is_test is true',
       (SELECT count(*) FROM typed WHERE test_flag)
UNION ALL
SELECT 'DQ12', 'integrity', 'Order customer missing from customers', 'customer_id not found',
       (SELECT count(*) FROM orders WHERE customer_id NOT IN (SELECT customer_id FROM customers))
UNION ALL
SELECT 'DQ13', 'integrity', 'Non-test order with unknown customer', 'As DQ12, excluding test rows',
       (SELECT count(*) FROM typed
        WHERE NOT test_flag AND customer_id NOT IN (SELECT customer_id FROM customers))
UNION ALL
SELECT 'DQ14', 'integrity', 'Order store missing from stores', 'store_id not found',
       (SELECT count(*) FROM orders WHERE store_id NOT IN (SELECT store_id FROM stores))
UNION ALL
SELECT 'DQ15', 'integrity', 'Order rider missing from riders', 'rider_id not found',
       (SELECT count(*) FROM orders WHERE rider_id NOT IN (SELECT rider_id FROM riders))
UNION ALL
SELECT 'DQ16', 'completeness', 'Required order field missing',
       'Any of ID, customer, store, rider, city, time, source, status, GMV, discount, fee, test flag is empty',
       (SELECT count(*) FROM orders
        WHERE order_id IS NULL OR customer_id IS NULL OR store_id IS NULL OR rider_id IS NULL
           OR city IS NULL OR created_at IS NULL OR source_system IS NULL OR status IS NULL
           OR gmv IS NULL OR discount IS NULL OR delivery_fee IS NULL OR is_test IS NULL)
UNION ALL
SELECT 'DQ17', 'validity', 'Unexpected order status', 'Not DELIVERED, REFUNDED or CANCELLED',
       (SELECT count(*) FROM orders WHERE status NOT IN ('DELIVERED', 'REFUNDED', 'CANCELLED'))
UNION ALL
SELECT 'DQ18', 'validity', 'Non-numeric money value', 'GMV, discount or fee cannot be read as a number',
       (SELECT count(*) FROM typed WHERE gmv_n IS NULL OR discount_n IS NULL OR fee_n IS NULL)
UNION ALL
SELECT 'DQ19', 'validity', 'Negative discount or delivery fee', 'Value below zero',
       (SELECT count(*) FROM typed WHERE discount_n < 0 OR fee_n < 0)
UNION ALL
SELECT 'DQ20', 'validity', 'Discount larger than GMV', 'Non-refund rows only',
       (SELECT count(*) FROM typed WHERE order_id NOT LIKE '%-R' AND discount_n > gmv_n)
UNION ALL
SELECT 'DQ21', 'operations', 'Delivery minutes inconsistent with status',
       'Delivered without minutes, or not delivered with minutes',
       (SELECT count(*) FROM orders WHERE (status = 'DELIVERED') <> (delivered_minutes IS NOT NULL))
UNION ALL
SELECT 'DQ22', 'operations', 'Implausible delivery time', 'Minutes at or below 0, or above 120',
       (SELECT count(*) FROM typed WHERE minutes_n <= 0 OR minutes_n > 120)
UNION ALL
SELECT 'DQ23', 'experiment', 'Customer without assignment', 'customer_id not in assignments',
       (SELECT count(*) FROM customers WHERE customer_id NOT IN (SELECT customer_id FROM assignments))
UNION ALL
SELECT 'DQ24', 'experiment', 'Assignment for unknown customer', 'customer_id not in customers',
       (SELECT count(*) FROM assignments WHERE customer_id NOT IN (SELECT customer_id FROM customers))
UNION ALL
SELECT 'DQ25', 'experiment', 'Customer assigned more than once', 'Rows minus distinct customers',
       (SELECT count(*) - count(DISTINCT customer_id) FROM assignments)
UNION ALL
SELECT 'DQ26', 'experiment', 'Unexpected experiment group', 'Not control or free_delivery',
       (SELECT count(*) FROM assignments WHERE experiment_group NOT IN ('control', 'free_delivery'))
UNION ALL
SELECT 'DQ30', 'validity', 'Non-test order with discount larger than GMV', 'As DQ20, excluding test rows',
       (SELECT count(*) FROM typed
        WHERE NOT test_flag AND order_id NOT LIKE '%-R' AND discount_n > gmv_n)
ORDER BY check_id;
