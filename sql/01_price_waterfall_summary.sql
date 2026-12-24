-- Report each deduction as positive dollars and a share of original list.
WITH periods AS (
    SELECT SUBSTR(order_date, 1, 7) AS period, f.* FROM fact_order_lines f
    UNION ALL
    SELECT 'Overall', f.* FROM fact_order_lines f
), totals AS (
    SELECT period, SUM(gross_list_revenue) AS list_usd,
           SUM(invoice_discount_usd) AS discount, SUM(invoice_revenue) AS invoice,
           SUM(rebate_accrual_usd) AS rebates, SUM(freight_absorbed_usd) AS freight,
           SUM(payment_discount_usd) AS payment, SUM(returns_credit_usd) AS credits,
           SUM(pocket_revenue) AS pocket, SUM(cogs_usd) AS cogs,
           SUM(cost_to_serve_usd) AS service, SUM(invoice_margin) AS invoice_margin,
           SUM(pocket_margin) AS margin
    FROM periods GROUP BY period
), trends AS (
    SELECT t.*, LAG(margin) OVER (ORDER BY period) AS previous_margin,
           AVG(margin) OVER (ORDER BY period ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS rolling
    FROM totals t
)
SELECT period, list_usd, discount, invoice, rebates, freight, payment, credits,
       pocket, cogs, service, invoice_margin, margin, list_usd - pocket AS leakage,
       100.0 * discount / list_usd AS discount_pct,
       100.0 * rebates / list_usd AS rebate_pct,
       100.0 * freight / list_usd AS freight_pct,
       100.0 * payment / list_usd AS payment_pct,
       100.0 * credits / list_usd AS credit_pct,
       100.0 * cogs / list_usd AS cogs_pct,
       100.0 * service / list_usd AS service_pct,
       100.0 * (list_usd - pocket) / list_usd AS leakage_pct,
       100.0 * margin / NULLIF(pocket, 0) AS margin_pct,
       CASE WHEN period <> 'Overall' THEN rolling END AS trailing_3m_margin,
       CASE WHEN period <> 'Overall' THEN 100.0 * (margin - previous_margin)
            / NULLIF(previous_margin, 0) END AS mom_margin_pct
FROM trends ORDER BY period;
