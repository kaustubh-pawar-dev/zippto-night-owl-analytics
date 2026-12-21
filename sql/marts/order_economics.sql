-- Inputs: fact_orders, dim_rider_cost, cost_params
-- Store cost is NOT included here; it is allocated per store-night separately.
CREATE TABLE fact_order_economics AS
WITH priced AS (
    SELECT f.*,
           p.full_cash_refund,
           p.goods_margin,
           CASE WHEN f.is_delivered OR p.charge_cancelled
                THEN CAST(r.rider_cost AS DOUBLE) ELSE 0 END AS rider_cost_inr,
           CASE WHEN f.is_delivered OR p.charge_cancelled
                THEN p.packaging_cost ELSE 0 END AS packaging_cost_inr
    FROM fact_orders f
    CROSS JOIN cost_params p
    LEFT JOIN dim_rider_cost r USING (order_hour)
),
revenue AS (
    SELECT *,
           CASE WHEN is_delivered THEN
               goods_margin * (
                   CAST(gmv - discount AS DOUBLE)
                   - CASE WHEN full_cash_refund THEN 0
                          ELSE CAST(refund_amount AS DOUBLE) END
               )
               + CAST(delivery_fee AS DOUBLE)
               - CASE WHEN full_cash_refund
                      THEN CAST(refund_amount AS DOUBLE) ELSE 0 END
           ELSE 0 END AS net_revenue
    FROM priced
),
margin AS (
    SELECT * EXCLUDE (full_cash_refund, goods_margin),
           net_revenue - rider_cost_inr - packaging_cost_inr AS contribution_margin
    FROM revenue
)
SELECT *,
       CASE WHEN net_revenue > 0
            THEN contribution_margin / net_revenue END AS cm_pct,
       CASE WHEN is_delivered
            THEN contribution_margin > 0 END AS is_margin_positive
FROM margin;
