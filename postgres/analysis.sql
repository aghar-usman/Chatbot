-- ERP Sales Operations Analytics — PostgreSQL case study
-- Question: What does delivered order value and delivery performance look like?
-- Definition: delivered order value = SUM(quantity * unit_price) for delivered orders.
-- This is an operational order-value metric, not accounting revenue.

-- 1. Quarter-level KPIs
WITH order_totals AS (
    SELECT o.order_id,
           SUM(oi.quantity * oi.unit_price) AS order_value
    FROM orders AS o
    JOIN order_items AS oi USING (order_id)
    WHERE o.status = 'delivered'
    GROUP BY o.order_id
)
SELECT COUNT(*) AS delivered_orders,
       SUM(order_value) AS delivered_order_value,
       ROUND(AVG(order_value), 2) AS average_delivered_order_value
FROM order_totals;

-- 2. Month-by-month delivered order value
SELECT DATE_TRUNC('month', o.order_date)::date AS month,
       SUM(oi.quantity * oi.unit_price) AS delivered_order_value,
       COUNT(DISTINCT o.order_id) AS delivered_orders
FROM orders AS o
JOIN order_items AS oi USING (order_id)
WHERE o.status = 'delivered'
GROUP BY 1
ORDER BY 1;

-- 3. Branch performance. Aggregate to one row per order before counting orders,
-- because one order can contain multiple order_items.
WITH order_totals AS (
    SELECT o.order_id,
           o.branch_id,
           o.promised_delivery_date,
           o.delivered_at,
           SUM(oi.quantity * oi.unit_price) AS order_value
    FROM orders AS o
    JOIN order_items AS oi USING (order_id)
    WHERE o.status = 'delivered'
    GROUP BY o.order_id, o.branch_id, o.promised_delivery_date, o.delivered_at
)
SELECT b.branch_name,
       COUNT(*) AS delivered_orders,
       SUM(ot.order_value) AS delivered_order_value,
       ROUND(
           100.0 * COUNT(*) FILTER (WHERE ot.delivered_at <= ot.promised_delivery_date)
           / NULLIF(COUNT(*), 0),
           1
       ) AS on_time_delivery_pct
FROM order_totals AS ot
JOIN branches AS b USING (branch_id)
GROUP BY b.branch_id, b.branch_name
ORDER BY on_time_delivery_pct, delivered_order_value DESC;

-- 4. Product contribution to delivered order value
WITH product_sales AS (
    SELECT p.product_id,
           p.product_name,
           SUM(oi.quantity * oi.unit_price) AS delivered_order_value
    FROM orders AS o
    JOIN order_items AS oi USING (order_id)
    JOIN products AS p USING (product_id)
    WHERE o.status = 'delivered'
    GROUP BY p.product_id, p.product_name
)
SELECT product_name,
       delivered_order_value,
       ROUND(100.0 * delivered_order_value / SUM(delivered_order_value) OVER (), 1) AS value_share_pct
FROM product_sales
ORDER BY delivered_order_value DESC;

-- 5. Repeat customers among customers with at least one delivered order
WITH customer_orders AS (
    SELECT c.customer_id,
           c.customer_name,
           COUNT(DISTINCT o.order_id) AS delivered_orders
    FROM customers AS c
    JOIN orders AS o USING (customer_id)
    WHERE o.status = 'delivered'
    GROUP BY c.customer_id, c.customer_name
)
SELECT COUNT(*) AS customers_with_delivered_orders,
       COUNT(*) FILTER (WHERE delivered_orders >= 2) AS repeat_customers
FROM customer_orders;

-- 6. Order status mix. This uses all placed orders, not just fulfilled orders.
SELECT status,
       COUNT(*) AS order_count,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS order_share_pct
FROM orders
GROUP BY status
ORDER BY order_count DESC, status;

