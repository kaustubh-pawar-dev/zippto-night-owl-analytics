-- One output row per raw row. Duplicates, refunds and test orders are handled later.
-- Inputs: raw_orders, city_map, source_offsets, hours, params
WITH parsed AS (
    SELECT *,
           CAST(replace(left(created_at, 19), 'T', ' ') AS TIMESTAMP) AS source_time
    FROM raw_orders
),
in_utc AS (
    SELECT p.*,
           p.source_time - to_minutes(s.utc_offset_minutes) AS created_at_utc
    FROM parsed p
    LEFT JOIN source_offsets s USING (source_system)
),
in_local AS (
    SELECT u.*,
           u.created_at_utc + to_minutes(x.local_offset_minutes) AS created_at_ist
    FROM in_utc u
    CROSS JOIN params x
)
SELECT
    l.order_id,
    l.customer_id,
    l.store_id,
    l.rider_id,
    l.city                              AS city_raw,
    m.city                              AS city,
    m.city IS NULL                      AS city_unmapped,
    l.created_at                        AS created_at_raw,
    l.source_system,
    l.created_at_utc,
    l.created_at_ist,
    CAST(l.created_at_ist AS DATE)      AS order_date,
    h.hour                              AS order_hour,
    dayname(l.created_at_ist)           AS weekday,
    CAST(date_trunc('week', l.created_at_ist) AS DATE) AS week_start,
    h.hour_band,
    h.is_night,
    CASE WHEN h.is_night
         THEN l.store_id || '_' || CAST(CAST(l.created_at_ist AS DATE) AS VARCHAR)
    END                                 AS store_night_id,
    l.status,
    CAST(l.gmv AS DECIMAL(12, 2))          AS gmv,
    CAST(l.discount AS DECIMAL(12, 2))     AS discount,
    CAST(l.delivery_fee AS DECIMAL(12, 2)) AS delivery_fee,
    l.promo_code,
    CAST(l.promised_minutes AS DOUBLE)     AS promised_minutes,
    CAST(l.delivered_minutes AS DOUBLE)    AS delivered_minutes,
    lower(l.is_test) = 'true'              AS is_test
FROM in_local l
LEFT JOIN city_map m ON m.city_key = lower(trim(l.city))
LEFT JOIN hours h ON h.hour = hour(l.created_at_ist);
