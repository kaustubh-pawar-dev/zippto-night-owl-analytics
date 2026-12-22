-- Q11. How many raw rows have timestamps stamped in UTC?
-- UTC rows carry a trailing Z. All raw rows are counted, duplicates included.
-- Tables: raw_orders
SELECT count(*) FILTER (WHERE created_at LIKE '%Z') AS utc_rows,
       count(*) FILTER (WHERE source_system = 'legacy_pos') AS legacy_pos_rows,
       count(*) AS raw_rows
FROM raw_orders;
