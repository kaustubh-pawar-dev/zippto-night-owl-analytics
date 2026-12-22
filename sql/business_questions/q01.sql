-- Q1. How many delivered orders are there after cleaning (all 16 weeks)?
-- Cleaned = duplicates removed, test orders excluded, refund rows are adjustments (not orders).
-- Tables: fact_orders
SELECT count(*) AS delivered_orders
FROM fact_orders
WHERE is_delivered;
