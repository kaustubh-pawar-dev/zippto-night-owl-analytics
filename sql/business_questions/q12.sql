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
