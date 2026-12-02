DROP VIEW IF EXISTS vw_missing_invoices;
DROP VIEW IF EXISTS vw_price_variances;
DROP VIEW IF EXISTS vw_duplicate_invoices;

CREATE VIEW vw_missing_invoices AS
SELECT
    o.order_id,
    o.customer_id,
    o.customer_name,
    o.region,
    o.product_sku,
    o.product_category,
    o.order_date,
    o.fiscal_quarter,
    o.quantity,
    o.unit_price,
    o.order_total,
    o.currency,
    o.order_status,
    'Missing Invoice' AS discrepancy_type
FROM system_orders AS o
LEFT JOIN actual_invoices AS i
    ON o.order_id = i.order_id
WHERE i.invoice_id IS NULL;

CREATE VIEW vw_price_variances AS
SELECT
    o.order_id,
    i.invoice_id,
    o.customer_id,
    o.customer_name,
    o.region,
    o.product_sku,
    o.product_category,
    o.order_date,
    i.invoice_date,
    o.fiscal_quarter,
    o.quantity AS ordered_quantity,
    i.invoiced_quantity,
    o.unit_price AS ordered_unit_price,
    i.invoiced_unit_price,
    ROUND(i.invoiced_unit_price - o.unit_price, 2) AS unit_price_variance,
    ROUND(((i.invoiced_unit_price - o.unit_price) / o.unit_price) * 100.0, 2) AS variance_pct,
    o.order_total AS ordered_total,
    i.invoiced_total,
    ROUND(i.invoiced_total - o.order_total, 2) AS financial_variance,
    ROUND(ABS(i.invoiced_total - o.order_total), 2) AS abs_financial_variance,
    CASE
        WHEN i.invoiced_unit_price > o.unit_price THEN 'Overbilled'
        ELSE 'Underbilled'
    END AS variance_direction
FROM system_orders AS o
INNER JOIN actual_invoices AS i
    ON o.order_id = i.order_id
WHERE ABS(i.invoiced_unit_price - o.unit_price) > 0.001;

CREATE VIEW vw_duplicate_invoices AS
WITH ranked_invoices AS (
    SELECT
        i.invoice_id,
        i.order_id,
        i.customer_id,
        o.customer_name,
        o.region,
        o.product_sku,
        o.order_date,
        i.invoice_date,
        o.fiscal_quarter,
        i.invoiced_quantity,
        i.invoiced_unit_price,
        i.invoiced_total,
        o.order_total,
        i.billing_status,
        ROW_NUMBER() OVER (
            PARTITION BY i.order_id
            ORDER BY i.invoice_date ASC, i.invoice_id ASC
        ) AS invoice_sequence,
        COUNT(*) OVER (
            PARTITION BY i.order_id
        ) AS invoice_count_for_order
    FROM actual_invoices AS i
    INNER JOIN system_orders AS o
        ON i.order_id = o.order_id
)
SELECT
    invoice_id,
    order_id,
    customer_id,
    customer_name,
    region,
    product_sku,
    order_date,
    invoice_date,
    fiscal_quarter,
    invoiced_quantity,
    invoiced_unit_price,
    invoiced_total,
    order_total,
    billing_status,
    invoice_sequence,
    invoice_count_for_order,
    CASE
        WHEN invoice_sequence > 1 THEN ROUND(invoiced_total, 2)
        ELSE 0.0
    END AS excess_exposure_amount
FROM ranked_invoices
WHERE invoice_count_for_order > 1
ORDER BY order_id ASC, invoice_sequence ASC;
