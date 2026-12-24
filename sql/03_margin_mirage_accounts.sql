-- Unearned discounts are a subset of all payment discounts.
WITH accounts AS (
    SELECT customer_id, SUM(invoice_revenue) AS invoice, SUM(invoice_margin) AS invoice_margin,
           SUM(rebate_accrual_usd) AS rebates, SUM(freight_absorbed_usd) AS freight,
           SUM(payment_discount_usd) AS payment, SUM(unearned_usd) AS unearned,
           SUM(returns_credit_usd) AS credits, SUM(cost_to_serve_usd) AS service,
           SUM(pocket_revenue) AS pocket, SUM(pocket_margin) AS margin
    FROM fact_order_lines GROUP BY customer_id
)
SELECT accounts.*, 100.0 * invoice_margin / NULLIF(invoice, 0) AS invoice_pct,
       100.0 * margin / NULLIF(pocket, 0) AS pocket_pct
FROM accounts WHERE invoice_margin > 0 AND margin < 0 ORDER BY margin;
