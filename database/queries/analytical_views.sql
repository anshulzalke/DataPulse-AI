-- =============================================================================
-- DataPulse AI - Analytical Views (dw schema)
-- Pre-aggregated star-schema views powering executive dashboards and NL2SQL.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- View: Monthly Sales Performance (with MoM Revenue Growth)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW dw.vw_monthly_sales AS
SELECT
    d.year,
    d.month,
    d.month_name,
    d.month_short,
    d.year_month,
    COUNT(DISTINCT f.order_id)                                                  AS total_orders,
    COUNT(f.sales_key)                                                          AS total_line_items,
    COUNT(DISTINCT f.customer_key)                                              AS unique_customers,
    COALESCE(SUM(f.quantity), 0)                                                AS total_quantity,
    COALESCE(SUM(f.gross_amount), 0)                                            AS gross_revenue,
    COALESCE(SUM(f.discount_amount), 0)                                         AS total_discounts,
    COALESCE(SUM(f.tax_amount), 0)                                              AS total_tax,
    COALESCE(SUM(f.net_amount), 0)                                              AS net_revenue,
    COALESCE(SUM(f.cost_amount), 0)                                             AS total_cost,
    COALESCE(SUM(f.profit_amount), 0)                                           AS total_profit,
    ROUND(
        COALESCE(SUM(f.profit_amount), 0) * 100.0
        / NULLIF(SUM(f.net_amount), 0),
        2
    )                                                                           AS profit_margin_pct,
    ROUND(
        COALESCE(SUM(f.net_amount), 0)
        / NULLIF(COUNT(DISTINCT f.order_id), 0),
        2
    )                                                                           AS avg_order_value,
    ROUND(
        (SUM(f.net_amount) - LAG(SUM(f.net_amount)) OVER (ORDER BY d.year, d.month)) * 100.0
        / NULLIF(LAG(SUM(f.net_amount)) OVER (ORDER BY d.year, d.month), 0),
        2
    )                                                                           AS mom_growth_pct
FROM dw.fact_sales f
JOIN dw.dim_date d
    ON f.date_key = d.date_key
WHERE LOWER(COALESCE(f.order_status, 'completed')) <> 'cancelled'
GROUP BY
    d.year,
    d.month,
    d.month_name,
    d.month_short,
    d.year_month
ORDER BY
    d.year,
    d.month;


-- -----------------------------------------------------------------------------
-- View: Category Performance
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW dw.vw_category_performance AS
SELECT
    p.category,
    COUNT(DISTINCT p.product_key)                                               AS product_count,
    COUNT(DISTINCT p.brand)                                                     AS brand_count,
    COUNT(DISTINCT f.order_id)                                                  AS total_orders,
    COALESCE(SUM(f.quantity), 0)                                                AS total_quantity,
    COALESCE(SUM(f.gross_amount), 0)                                            AS gross_revenue,
    COALESCE(SUM(f.discount_amount), 0)                                         AS total_discounts,
    COALESCE(SUM(f.net_amount), 0)                                              AS net_revenue,
    COALESCE(SUM(f.cost_amount), 0)                                             AS total_cost,
    COALESCE(SUM(f.profit_amount), 0)                                           AS total_profit,
    ROUND(
        COALESCE(SUM(f.profit_amount), 0) * 100.0
        / NULLIF(SUM(f.net_amount), 0),
        2
    )                                                                           AS profit_margin_pct,
    ROUND(COALESCE(AVG(f.unit_price), 0), 2)                                    AS avg_unit_price,
    ROUND(
        COALESCE(SUM(f.net_amount), 0) * 100.0
        / NULLIF(SUM(SUM(f.net_amount)) OVER (), 0),
        2
    )                                                                           AS revenue_share_pct,
    RANK() OVER (ORDER BY COALESCE(SUM(f.net_amount), 0) DESC)                  AS revenue_rank
FROM dw.fact_sales f
JOIN dw.dim_products p
    ON f.product_key = p.product_key
WHERE LOWER(COALESCE(f.order_status, 'completed')) <> 'cancelled'
GROUP BY
    p.category
ORDER BY
    net_revenue DESC;


-- -----------------------------------------------------------------------------
-- View: Regional Sales Performance
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW dw.vw_regional_sales AS
SELECT
    COALESCE(NULLIF(f.region, ''), c.region, 'Unknown')                         AS region,
    COUNT(DISTINCT COALESCE(NULLIF(f.country, ''), c.country))                  AS country_count,
    COUNT(DISTINCT f.customer_key)                                              AS unique_customers,
    COUNT(DISTINCT f.order_id)                                                  AS total_orders,
    COALESCE(SUM(f.quantity), 0)                                                AS total_quantity,
    COALESCE(SUM(f.gross_amount), 0)                                            AS gross_revenue,
    COALESCE(SUM(f.discount_amount), 0)                                         AS total_discounts,
    COALESCE(SUM(f.net_amount), 0)                                              AS net_revenue,
    COALESCE(SUM(f.cost_amount), 0)                                             AS total_cost,
    COALESCE(SUM(f.profit_amount), 0)                                           AS total_profit,
    ROUND(
        COALESCE(SUM(f.profit_amount), 0) * 100.0
        / NULLIF(SUM(f.net_amount), 0),
        2
    )                                                                           AS profit_margin_pct,
    ROUND(
        COALESCE(SUM(f.net_amount), 0)
        / NULLIF(COUNT(DISTINCT f.order_id), 0),
        2
    )                                                                           AS avg_order_value,
    ROUND(
        COALESCE(SUM(f.net_amount), 0) * 100.0
        / NULLIF(SUM(SUM(f.net_amount)) OVER (), 0),
        2
    )                                                                           AS revenue_share_pct,
    RANK() OVER (ORDER BY COALESCE(SUM(f.net_amount), 0) DESC)                  AS revenue_rank
FROM dw.fact_sales f
JOIN dw.dim_customers c
    ON f.customer_key = c.customer_key
WHERE LOWER(COALESCE(f.order_status, 'completed')) <> 'cancelled'
GROUP BY
    COALESCE(NULLIF(f.region, ''), c.region, 'Unknown')
ORDER BY
    net_revenue DESC;
