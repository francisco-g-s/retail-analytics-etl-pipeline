-- ============================================================================
-- 02_analytics.sql
-- Consultas analíticas de negocio y observabilidad sobre el esquema bi_sales
-- ============================================================================

-- 1. Rendimiento diario, acumulado y variación día a día (Window Functions)
WITH daily_sales AS (
    SELECT
        order_date,
        COUNT(DISTINCT order_id) AS total_orders,
        SUM(quantity) AS units_sold,
        SUM(discount_amount) AS total_discounts,
        SUM(net_revenue) AS net_revenue,
        SUM(gross_margin) AS gross_margin
    FROM bi_sales.fact_ventas
    GROUP BY order_date
)
SELECT
    order_date,
    total_orders,
    units_sold,
    ROUND(total_discounts, 2) AS total_discounts,
    ROUND(net_revenue, 2) AS net_revenue,
    ROUND(gross_margin, 2) AS gross_margin,
    ROUND(
        CASE
            WHEN net_revenue > 0 THEN (gross_margin / net_revenue) * 100
            ELSE 0
        END,
        2
    ) AS gross_margin_pct,
    ROUND(SUM(net_revenue) OVER (ORDER BY order_date), 2) AS cumulative_net_revenue,
    ROUND(
        net_revenue - LAG(net_revenue) OVER (ORDER BY order_date),
        2
    ) AS dod_revenue_diff
FROM daily_sales
ORDER BY order_date DESC;


-- 2. Rentabilidad por categoría y canal de venta (Mix de negocio)
SELECT
    p.category,
    f.channel,
    COUNT(DISTINCT f.order_id) AS orders_count,
    SUM(f.quantity) AS units_sold,
    ROUND(SUM(f.net_revenue), 2) AS net_revenue,
    ROUND(SUM(f.gross_margin), 2) AS gross_margin,
    ROUND(
        CASE
            WHEN SUM(f.net_revenue) > 0 THEN (SUM(f.gross_margin) / SUM(f.net_revenue)) * 100
            ELSE 0
        END,
        2
    ) AS margin_pct,
    ROUND(
        (SUM(f.net_revenue) / NULLIF(SUM(SUM(f.net_revenue)) OVER (), 0)) * 100,
        2
    ) AS revenue_share_pct
FROM bi_sales.fact_ventas f
JOIN bi_sales.dim_productos p
    ON f.product_id = p.product_id
GROUP BY p.category, f.channel
ORDER BY net_revenue DESC;


-- 3. Riesgo de rotura de stock vs. velocidad de venta
WITH product_velocity AS (
    SELECT
        p.product_id,
        p.product_name,
        p.category,
        p.stock,
        p.unit_cost,
        COALESCE(SUM(f.quantity), 0) AS total_units_sold,
        COUNT(DISTINCT f.order_date) AS active_days,
        COALESCE(SUM(f.net_revenue), 0) AS total_net_revenue
    FROM bi_sales.dim_productos p
    LEFT JOIN bi_sales.fact_ventas f
        ON p.product_id = f.product_id
    GROUP BY p.product_id, p.product_name, p.category, p.stock, p.unit_cost
)
SELECT
    product_id,
    product_name,
    category,
    stock AS current_stock,
    total_units_sold,
    ROUND(total_net_revenue, 2) AS total_net_revenue,
    ROUND(
        CASE
            WHEN active_days > 0 THEN total_units_sold::NUMERIC / active_days
            ELSE 0
        END,
        2
    ) AS avg_daily_units,
    ROUND(
        CASE
            WHEN active_days > 0 AND (total_units_sold::NUMERIC / active_days) > 0
                THEN stock / (total_units_sold::NUMERIC / active_days)
            ELSE NULL
        END,
        1
    ) AS estimated_days_of_cover,
    CASE
        WHEN stock = 0 THEN 'OUT_OF_STOCK'
        WHEN active_days > 0
             AND (total_units_sold::NUMERIC / active_days) > 0
             AND (stock / (total_units_sold::NUMERIC / active_days)) < 7 THEN 'HIGH_RISK'
        WHEN stock < 15 THEN 'LOW_STOCK'
        ELSE 'HEALTHY'
    END AS stock_status
FROM product_velocity
ORDER BY total_net_revenue DESC, current_stock ASC;


-- 4. Observabilidad y trazabilidad de ejecuciones ETL
SELECT
    run_id,
    started_at,
    finished_at,
    EXTRACT(EPOCH FROM (COALESCE(finished_at, NOW()) - started_at))::NUMERIC(10, 2) AS duration_seconds,
    status,
    rows_processed,
    COALESCE(error_message, 'Sin errores') AS error_message
FROM bi_sales.etl_runs
ORDER BY started_at DESC
LIMIT 20;