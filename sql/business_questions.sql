-- Q1
SELECT COUNT(*) AS total_orders
FROM orders;

-- Q2
SELECT city, ROUND(SUM(net_gmv), 2) AS net_gmv
FROM orders WHERE is_post_launch = TRUE
GROUP BY city ORDER BY net_gmv DESC;

-- Q3
SELECT COUNT(*) AS total_orders,
       COUNT(*) FILTER (WHERE is_night) AS night_orders,
       ROUND(100.0 * COUNT(*) FILTER (WHERE is_night) / COUNT(*), 4) AS night_share_pct
FROM orders WHERE is_post_launch = TRUE;

-- Q4
SELECT daypart, ROUND(AVG(gmv), 2) AS aov
FROM orders WHERE is_post_launch = TRUE
GROUP BY daypart ORDER BY daypart DESC;

-- Q5
SELECT daypart, ROUND(100.0 * AVG(CAST(is_on_time AS INTEGER)), 4) AS on_time_pct
FROM orders WHERE is_post_launch = TRUE
GROUP BY daypart ORDER BY daypart DESC;

-- Q6
WITH totals AS (
    SELECT daypart, COUNT(*) AS order_count, SUM(variable_cm) AS variable_margin
    FROM orders WHERE is_post_launch = TRUE GROUP BY daypart
)
SELECT daypart, ROUND((variable_margin -
    CASE WHEN daypart = 'Night' THEN (SELECT SUM(night_store_cost) FROM store_nights)
    ELSE 0 END) / order_count, 2) AS cm_per_order
FROM totals ORDER BY daypart DESC;

-- Q7
WITH costs AS (
    SELECT city, SUM(night_store_cost) AS fixed_cost FROM store_nights GROUP BY city
)
SELECT c.city, COUNT(o.order_id) AS night_orders,
       ROUND((COALESCE(SUM(o.variable_cm), 0) - c.fixed_cost) / NULLIF(COUNT(o.order_id), 0), 2) AS cm_per_order
FROM costs c LEFT JOIN orders o
    ON o.city = c.city AND o.is_post_launch = TRUE AND o.is_night = TRUE
GROUP BY c.city, c.fixed_cost
HAVING COUNT(o.order_id) > 0
ORDER BY cm_per_order;

-- Q8
WITH customers AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM orders WHERE is_post_launch = TRUE AND is_night = TRUE
    GROUP BY customer_id
)
SELECT COUNT(*) AS night_customers,
       COUNT(*) FILTER (WHERE night_orders >= 2) AS repeat_customers,
       ROUND(100.0 * COUNT(*) FILTER (WHERE night_orders >= 2) / COUNT(*), 4) AS repeat_rate_pct
FROM customers;

-- Q9
SELECT daypart, ROUND(SUM(refund_gmv), 2) AS refund_gmv,
       ROUND(SUM(gmv), 2) AS gmv,
       ROUND(100.0 * SUM(refund_gmv) / NULLIF(SUM(gmv), 0), 4) AS refund_rate_pct
FROM orders WHERE is_post_launch = TRUE
GROUP BY daypart ORDER BY daypart DESC;

-- Q10
SELECT rows_affected AS duplicate_rows_removed
FROM audit WHERE issue = 'Duplicate transactions';

-- Q11
SELECT rows_affected AS raw_utc_rows
FROM audit WHERE issue = 'Raw UTC timestamps';

-- Q12
WITH counts AS (
    SELECT a.experiment_group, COUNT(DISTINCT a.customer_id) AS assigned_users,
           COUNT(o.order_id) AS night_orders
    FROM assignments a LEFT JOIN orders o ON a.customer_id = o.customer_id
         AND o.is_post_launch = TRUE AND o.is_night = TRUE
    GROUP BY a.experiment_group
), rates AS (
    SELECT *, 1.0 * night_orders / assigned_users AS rate FROM counts
)
SELECT experiment_group, assigned_users, night_orders, ROUND(rate, 6) AS orders_per_user,
       CASE WHEN experiment_group = 'free_delivery'
            THEN ROUND(100.0 * (rate / (SELECT rate FROM rates WHERE experiment_group = 'control') - 1), 4)
       END AS lift_pct
FROM rates ORDER BY experiment_group;
