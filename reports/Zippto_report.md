# CFO memo: Zippto Night Owl

Decision requested: change night delivery. Do not keep it as it is. Basis: 28 September to 22 November 2026 (8 weeks), delivered orders.

## Evidence

- A night order loses INR 21.52 of contribution margin; a day order makes INR 97.17. Night delivery lost INR 631,513 in total.
- Losses are concentrated: Hyderabad -52.14 and Gurugram -50.65 INR per night order, against Mumbai -9.41 and Bengaluru -1.77. Break-even needs about 50 night orders per store per night once refunded margin is also deducted; the average is 33.
- Free delivery raised night orders per user by 14.85% on average, but the lift was about zero by week 8 and total margin per assigned customer (after refunds, before store cost) fell 2.14%.

## Actions

- Charge the night delivery fee again.
- Close night service in Gurugram and Hyderabad, in stages.
- Keep Mumbai and Bengaluru for an 8-week review; stop them if they miss break-even.

## Financial impact over a comparable 8 weeks

| Choice | Night margin | Change |
|---|---|---|
| Keep as it is | -INR 631,513 | INR 0 |
| Close Gurugram and Hyderabad | -INR 102,237 | INR 529,276 |
| Stop everywhere | INR 0 | INR 631,513 |

Closure figures assume those night orders are lost and day orders do not change. Separately, charging everyone the fee would have added about INR 268,664 (after refunds, if all customers behaved like the control group). Do not add it to the table.

## Risks

Stopping everywhere saves more on current figures; keeping two cities is a judgement that the fee can close their gap. Night service may support daytime orders, which this data cannot measure. Costs come from a single cost sheet.

## Monitor weekly

Night orders per store per night, night margin per order, daytime orders of night customers in closed and open cities, and night repeat rate.

# Analytical report

Repository: https://github.com/kaustubh-pawar-dev/zippto-night-owl-analytics

Live dashboard: https://zippto-night-owl-analytics-2tqxtnhideyjhfr8pfd5w7.streamlit.app/

## Method

- Data was cleaned in SQL (DuckDB) and checked separately in pandas.
- Night means 00:00 to 03:59 IST. App timestamps without a marker are read as IST and legacy POS timestamps as UTC.
- Net revenue = 22% of (GMV - discount) + delivery fee. Contribution margin also deducts rider, packaging and night store cost. Store cost covers every night-enabled store on every night since launch.
- A second figure removes the margin on refunded goods.

## Data quality

| Issue | Rows | Fix |
|---|---|---|
| Exact duplicate order rows | 1,133 | Keep one copy |
| Order ID repeated by non-identical rows | 2,569 | Keep one row per order ID, preferring app |
| City spelled differently from the store reference | 102,359 | Map spellings to four cities |
| Timestamp without timezone marker | 238,025 | Read app as IST and legacy_pos as UTC |
| Test order rows | 900 | Exclude and keep an audit copy |
| Refund rows | 10,005 | Attach to the original order |

## Business questions

### Q1. How many delivered orders are there after cleaning (all 16 weeks)?

316,981 delivered orders.

Caveat: Cancelled orders are excluded. Orders that were later refunded still count as delivered. SQL: sql/business_questions/q01.sql

### Q2. What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.

Bengaluru INR 32,123,771.74, Mumbai INR 29,164,027.49, Gurugram INR 17,017,372.66, Hyderabad INR 16,815,852.52.

Caveat: A refund is netted against its original order's city and date. SQL: sql/business_questions/q02.sql

### Q3. What share of orders since launch are night orders (%)?

16.89% of delivered orders since launch are night orders.

Caveat: Share of delivered orders, not of all customer activity. SQL: sql/business_questions/q03.sql

### Q4. What is the average order value (GMV) of night orders and of day orders since launch?

Night INR 475.08, day INR 575.30.

Caveat: GMV before discounts and refunds. SQL: sql/business_questions/q04.sql

### Q5. What is the on-time % (delivered within the promised minutes) for night and for day orders since launch?

Night 80.31%, day 66.58%.

Caveat: Not tested for statistical significance, and no cause is established. SQL: sql/business_questions/q05.sql

### Q6. What is the contribution margin per order for night and for day orders since launch?

Night INR -21.52 per order, day INR 97.17. Removing the margin on refunded goods gives night INR -24.36, day INR 94.88.

Caveat: Uses the cost sheet formula as written. Night bears the full store cost of every night-enabled store on every night since launch; day carries no store cost because none is given. Both experiment groups are pooled. SQL: sql/business_questions/q06.sql

### Q7. Which city has the most negative contribution margin per night order?

Hyderabad. Per night order: Hyderabad INR -52.14, Gurugram INR -50.65, Mumbai INR -9.41, Bengaluru INR -1.77.

Caveat: Per-order ranking; the largest total loss is a separate question. SQL: sql/business_questions/q07.sql

### Q8. What is the night repeat rate: of customers with at least one night order since launch, what % placed 2 or more?

85.72% of night customers placed 2 or more night orders.

Caveat: Counts only customers who ordered at night, within 8 weeks. SQL: sql/business_questions/q08.sql

### Q9. What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch?

Night 2.72%, day 1.81%.

Caveat: Refunded GMV over GMV of delivered orders in the same segment. SQL: sql/business_questions/q09.sql

### Q10. How many duplicate order rows did you remove?

3,702 rows (1,133 identical copies plus 2,569 repeats of an order ID).

Caveat: Includes duplicated refund and test rows. SQL: sql/business_questions/q10.sql

### Q11. How many raw rows have timestamps stamped in UTC?

102,224 of 340,249 raw rows.

Caveat: Counted before removing duplicates. Equals the legacy_pos row count. SQL: sql/business_questions/q11.sql

### Q12. Night orders per assigned user in the free-delivery and control groups since launch, and the % lift?

Control 0.6501, free delivery 0.7467: a lift of 14.85%.

Caveat: Per assigned user, including users who never ordered. Significance and confidence intervals are in the experiment analysis. SQL: sql/business_questions/q12.sql

Validation: each answer was recomputed in pandas. For Q12 the exact lift is 14.855% (shown as 14.85%); the check shows 14.86%, which is what dividing the rounded per-user figures (0.7467 and 0.6501) gives.

## Experiment

Customer-level randomisation, all 42,000 assigned customers, including those with no orders. Sample ratio test p = 0.339. The joint pre-launch balance test failed (p = 0.0009); individual differences are small and the adjusted night-order lift is about 14.9%. The weekly effect fades to about zero by week 8, so the average must not be projected forward. Margin below is after refunds and before night store cost.

| Metric | Control | Free | Lift % | Verdict |
|---|---|---|---|---|
| Night conversion (>=1 night order) | 0.212 | 0.215 | 1.67 | no detectable difference |
| Night orders per assigned customer | 0.650 | 0.747 | 14.85 | higher (material) |
| All margin per assigned customer | 362.118 | 354.365 | -2.14 | lower (material) |
| AOV, night orders | 474.543 | 475.536 | 0.21 | no detectable difference |
| Night repeat (>=2 night orders, of assigned) | 0.176 | 0.190 | 7.59 | higher (material) |
| Day orders per assigned customer | 3.421 | 3.454 | 0.95 | no detectable difference |
| All orders per assigned customer | 4.071 | 4.201 | 3.17 | higher (material) |
| Purchase conversion (>=1 order, any time) | 0.895 | 0.895 | 0.05 | no detectable difference |
| Night GMV per assigned customer | 308.514 | 355.085 | 15.10 | higher (material) |
| Night fee revenue per assigned customer | 16.253 | 0.000 | -100.00 | lower (material) |
| Night margin per assigned customer | 38.442 | 25.708 | -33.13 | lower (material) |
| All GMV per assigned customer | 2272.458 | 2346.425 | 3.25 | higher (material) |
| Margin per night order | 59.130 | 34.429 | -41.77 | lower (material) |
| Fee revenue per night order | 25.000 | 0.000 | -100.00 | lower (material) |
| AOV, all orders | 558.148 | 558.588 | 0.08 | no detectable difference |
| Margin per order, all orders | 88.941 | 84.360 | -5.15 | lower (material) |

### Confidence intervals and p-values

95% confidence interval of the lift. p-values are Holm-adjusted.

| Metric | Lift % | 95% interval (%) | Adjusted p |
|---|---|---|---|
| Night conversion (>=1 night order) | 1.67 | -1.99 to 5.28 | 0.7546 |
| Night orders per assigned customer | 14.85 | 10.09 to 19.43 | <0.0001 |
| All margin per assigned customer | -2.14 | -3.80 to -0.47 | 0.0419 |
| AOV, night orders | 0.21 | -0.91 to 1.41 | 0.7546 |
| Night repeat (>=2 night orders, of assigned) | 7.59 | 3.35 to 11.74 | 0.0016 |
| Day orders per assigned customer | 0.95 | -0.72 to 2.74 | 0.8255 |
| All orders per assigned customer | 3.17 | 1.63 to 4.83 | 0.0007 |
| Purchase conversion (>=1 order, any time) | 0.05 | -0.61 to 0.74 | 1.0000 |
| Night GMV per assigned customer | 15.10 | 10.09 to 20.02 | <0.0001 |
| Night fee revenue per assigned customer | -100.00 | -100.00 to -100.00 | <0.0001 |
| Night margin per assigned customer | -33.13 | -36.40 to -29.80 | <0.0001 |
| All GMV per assigned customer | 3.25 | 1.62 to 4.96 | 0.0007 |
| Margin per night order | -41.77 | -43.36 to -40.12 | <0.0001 |
| Fee revenue per night order | -100.00 | -100.00 to -100.00 | <0.0001 |
| AOV, all orders | 0.08 | -0.39 to 0.54 | 1.0000 |
| Margin per order, all orders | -5.15 | -5.86 to -4.46 | <0.0001 |

### Baseline balance before launch

| Measure | Control | Free | Std. difference | p | Holm p |
|---|---|---|---|---|---|
| Delivered orders per customer, 8 pre-launch weeks | 3.4141 | 3.4076 | -0.0021 | 0.8257 | 1.0000 |
| GMV per customer, pre-launch (INR) | 1972.9106 | 1961.7794 | -0.0061 | 0.5337 | 1.0000 |
| Contribution margin per customer, pre-launch (INR) | 325.9711 | 323.3703 | -0.0083 | 0.3934 | 1.0000 |
| Days from signup to assignment | 256.5688 | 253.6172 | -0.0255 | 0.0088 | 0.0704 |
| Placed at least one pre-launch order | 0.8577 | 0.8682 | 0.0306 | 0.0017 | 0.0153 |
| Share in Bengaluru | 0.3406 | 0.3439 | 0.0069 | 0.4784 | 1.0000 |
| Share in Gurugram | 0.1817 | 0.1767 | -0.0129 | 0.1852 | 1.0000 |
| Share in Hyderabad | 0.1785 | 0.1767 | -0.0048 | 0.6203 | 1.0000 |
| Share in Mumbai | 0.2992 | 0.3027 | 0.0077 | 0.4311 | 1.0000 |

### Weekly effects: night orders per assigned customer

Difference is free delivery minus control. p-values are not adjusted.

| Week | Control | Free | Difference | 95% interval | Lift % | p |
|---|---|---|---|---|---|---|
| 1 | 0.0794 | 0.1084 | 0.0290 | 0.0222 to 0.0358 | 36.57 | <0.0001 |
| 2 | 0.0789 | 0.1003 | 0.0214 | 0.0149 to 0.0280 | 27.19 | <0.0001 |
| 3 | 0.0851 | 0.0954 | 0.0103 | 0.0037 to 0.0169 | 12.05 | 0.0023 |
| 4 | 0.0790 | 0.0904 | 0.0114 | 0.0051 to 0.0177 | 14.42 | 0.0004 |
| 5 | 0.0801 | 0.0883 | 0.0082 | 0.0019 to 0.0145 | 10.19 | 0.0112 |
| 6 | 0.0815 | 0.0917 | 0.0102 | 0.0038 to 0.0166 | 12.51 | 0.0017 |
| 7 | 0.0819 | 0.0880 | 0.0061 | -0.0003 to 0.0125 | 7.47 | 0.0620 |
| 8 | 0.0843 | 0.0842 | -0.0000 | -0.0063 to 0.0063 | -0.03 | 0.9940 |

## Limitations

- Eight weeks of night service; demand may not be mature.
- No test of service against no service, so effects on daytime orders are unknown.
- The dataset has no item-level table and its README does not say if it is real.

## SQL appendix

### sql/business_questions/q01.sql

    -- Q1. How many delivered orders are there after cleaning (all 16 weeks)?
    -- Cleaned = duplicates removed, test orders excluded, refund rows are adjustments (not orders).
    -- Tables: fact_orders
    SELECT count(*) AS delivered_orders
    FROM fact_orders
    WHERE is_delivered;

### sql/business_questions/q02.sql

    -- Q2. Net GMV (GMV minus refunds) by city since launch, ranked.
    -- Delivered orders placed on or after the launch date; a refund belongs to its original order.
    -- Tables: fact_orders, params
    SELECT rank() OVER (ORDER BY sum(f.gmv - f.refund_amount) DESC) AS rank,
           f.city,
           count(*) AS delivered_orders,
           round(sum(f.gmv), 2) AS gmv,
           round(sum(f.refund_amount), 2) AS refunds,
           round(sum(f.gmv - f.refund_amount), 2) AS net_gmv
    FROM fact_orders f
    CROSS JOIN params p
    WHERE f.is_delivered AND f.order_date >= p.launch_date
    GROUP BY f.city
    ORDER BY rank;

### sql/business_questions/q03.sql

    -- Q3. Share of orders since launch that are night orders (%).
    -- Delivered orders only; night = 00:00 to before 04:00 IST.
    -- Tables: fact_orders, params
    SELECT count(*) FILTER (WHERE f.is_night) AS night_orders,
           count(*) AS all_orders,
           round(100.0 * count(*) FILTER (WHERE f.is_night) / count(*), 2) AS night_share_pct
    FROM fact_orders f
    CROSS JOIN params p
    WHERE f.is_delivered AND f.order_date >= p.launch_date;

### sql/business_questions/q04.sql

    -- Q4. Average order value (GMV) of night and of day orders since launch.
    -- AOV = GMV / delivered orders, before discounts and refunds.
    -- Tables: fact_orders, params
    SELECT CASE WHEN f.is_night THEN 'night' ELSE 'day' END AS segment,
           count(*) AS delivered_orders,
           round(avg(f.gmv), 2) AS aov
    FROM fact_orders f
    CROSS JOIN params p
    WHERE f.is_delivered AND f.order_date >= p.launch_date
    GROUP BY f.is_night
    ORDER BY f.is_night DESC;

### sql/business_questions/q05.sql

    -- Q5. On-time % (delivered within the promised minutes), night and day, since launch.
    -- On time = delivered_minutes <= promised_minutes, over delivered orders that have both values.
    -- Tables: fact_orders, params
    SELECT CASE WHEN f.is_night THEN 'night' ELSE 'day' END AS segment,
           count(*) AS measured_orders,
           count(*) FILTER (WHERE f.delivered_minutes <= f.promised_minutes) AS on_time_orders,
           round(100.0 * count(*) FILTER (WHERE f.delivered_minutes <= f.promised_minutes)
                 / count(*), 2) AS on_time_pct
    FROM fact_orders f
    CROSS JOIN params p
    WHERE f.is_delivered AND f.order_date >= p.launch_date
      AND f.delivered_minutes IS NOT NULL AND f.promised_minutes IS NOT NULL
    GROUP BY f.is_night
    ORDER BY f.is_night DESC;

### sql/business_questions/q06.sql

    -- Q6. Contribution margin per order, night and day, since launch.
    -- Net revenue = goods margin x (GMV - discount) + delivery fee   (cost sheet formula)
    -- CM = net revenue - rider cost (IST hour) - packaging; night also bears the full night
    -- store cost of every night-enabled store on every night since launch, including nights
    -- with no orders. cm_after_refunds_per_order also removes the margin on refunded goods.
    -- Tables: fact_orders, dim_rider_cost, fact_store_night, cost_params, params
    WITH orders AS (
        SELECT f.is_night,
               p.goods_margin * CAST(f.gmv - f.discount AS DOUBLE)
                 + CAST(f.delivery_fee AS DOUBLE)
                 - CAST(r.rider_cost AS DOUBLE) - p.packaging_cost AS cm,
               p.goods_margin * CAST(f.refund_amount AS DOUBLE) AS refund_margin_lost
        FROM fact_orders f
        JOIN dim_rider_cost r USING (order_hour)
        CROSS JOIN cost_params p
        CROSS JOIN params l
        WHERE f.is_delivered AND f.order_date >= l.launch_date
    ),
    store AS (
        SELECT sum(store_cost) AS night_store_cost FROM fact_store_night
    )
    SELECT CASE WHEN o.is_night THEN 'night' ELSE 'day' END AS segment,
           count(*) AS delivered_orders,
           round(sum(o.cm), 2) AS cm_before_store_cost,
           round(CASE WHEN o.is_night THEN s.night_store_cost ELSE 0 END, 2) AS night_store_cost,
           round((sum(o.cm) - CASE WHEN o.is_night THEN s.night_store_cost ELSE 0 END)
                 / count(*), 2) AS cm_per_order,
           round((sum(o.cm) - sum(o.refund_margin_lost)
                  - CASE WHEN o.is_night THEN s.night_store_cost ELSE 0 END)
                 / count(*), 2) AS cm_after_refunds_per_order
    FROM orders o
    CROSS JOIN store s
    GROUP BY o.is_night, s.night_store_cost
    ORDER BY o.is_night DESC;

### sql/business_questions/q07.sql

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

### sql/business_questions/q08.sql

    -- Q8. Night repeat rate: of customers with a night order since launch, % with 2 or more.
    -- Delivered night orders only.
    -- Tables: fact_orders, params
    WITH per_customer AS (
        SELECT f.customer_id, count(*) AS night_orders
        FROM fact_orders f
        CROSS JOIN params p
        WHERE f.is_delivered AND f.is_night AND f.order_date >= p.launch_date
        GROUP BY f.customer_id
    )
    SELECT count(*) AS night_customers,
           count(*) FILTER (WHERE night_orders >= 2) AS repeat_customers,
           round(100.0 * count(*) FILTER (WHERE night_orders >= 2) / count(*), 2) AS night_repeat_pct
    FROM per_customer;

### sql/business_questions/q09.sql

    -- Q9. Refund rate (refunded GMV as % of GMV), night and day, since launch.
    -- Delivered orders; a refund is counted in the segment of its original order.
    -- Tables: fact_orders, params
    SELECT CASE WHEN f.is_night THEN 'night' ELSE 'day' END AS segment,
           round(sum(f.gmv), 2) AS gmv,
           round(sum(f.refund_amount), 2) AS refunded_gmv,
           round(100.0 * sum(f.refund_amount) / sum(f.gmv), 2) AS refund_rate_pct
    FROM fact_orders f
    CROSS JOIN params p
    WHERE f.is_delivered AND f.order_date >= p.launch_date
    GROUP BY f.is_night
    ORDER BY f.is_night DESC;

### sql/business_questions/q10.sql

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

### sql/business_questions/q11.sql

    -- Q11. How many raw rows have timestamps stamped in UTC?
    -- UTC rows carry a trailing Z. All raw rows are counted, duplicates included.
    -- Tables: raw_orders
    SELECT count(*) FILTER (WHERE created_at LIKE '%Z') AS utc_rows,
           count(*) FILTER (WHERE source_system = 'legacy_pos') AS legacy_pos_rows,
           count(*) AS raw_rows
    FROM raw_orders;

### sql/business_questions/q12.sql

    -- Q12. Night orders per assigned user since launch, free delivery vs control, and % lift.
    -- Denominator = every assigned customer, including those who never ordered.
    -- Numerator = delivered night orders placed since launch.
    -- Tables: fact_orders, dim_customers, params
    WITH users AS (
        SELECT experiment_group, count(*) AS assigned_users
        FROM dim_customers
        GROUP BY experiment_group
    ),
    night AS (
        SELECT f.experiment_group, count(*) AS night_orders
        FROM fact_orders f
        CROSS JOIN params p
        WHERE f.is_delivered AND f.is_night AND f.order_date >= p.launch_date
        GROUP BY f.experiment_group
    ),
    rates AS (
        SELECT u.experiment_group, u.assigned_users, n.night_orders,
               n.night_orders * 1.0 / u.assigned_users AS orders_per_user
        FROM users u
        JOIN night n USING (experiment_group)
    )
    SELECT r.experiment_group, r.assigned_users, r.night_orders,
           round(r.orders_per_user, 4) AS night_orders_per_user,
           round(100.0 * (r.orders_per_user / c.orders_per_user - 1), 2) AS lift_vs_control_pct
    FROM rates r
    CROSS JOIN (SELECT orders_per_user FROM rates WHERE experiment_group = 'control') c
    ORDER BY r.experiment_group;
