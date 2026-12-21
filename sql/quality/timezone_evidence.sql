-- Orders present in BOTH systems must describe the same instant.
-- Test each way of reading the two clocks and count the pairs that agree.
WITH times AS (
    SELECT DISTINCT order_id, source_system,
           CAST(replace(left(created_at, 19), 'T', ' ') AS TIMESTAMP) AS t
    FROM raw_orders
),
pairs AS (
    SELECT a.t AS app_time, l.t AS legacy_time
    FROM times a
    JOIN times l USING (order_id)
    WHERE a.source_system = 'app' AND l.source_system = 'legacy_pos'
),
readings(app_read_as, legacy_read_as, app_offset, legacy_offset) AS (
    VALUES ('IST', 'UTC', 330, 0), ('UTC', 'UTC', 0, 0),
           ('IST', 'IST', 330, 330), ('UTC', 'IST', 0, 330)
)
SELECT r.app_read_as, r.legacy_read_as,
       count(*) AS pairs,
       count(*) FILTER (
           WHERE p.app_time - to_minutes(r.app_offset)
               = p.legacy_time - to_minutes(r.legacy_offset)
       ) AS matching_pairs
FROM readings r
CROSS JOIN pairs p
GROUP BY r.app_read_as, r.legacy_read_as
ORDER BY matching_pairs DESC, r.app_read_as, r.legacy_read_as;
