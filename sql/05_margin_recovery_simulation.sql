-- Freeze eligibility at original invoice. Restore distinct charges in sequence.
-- Only lift the remaining gap to the historical P10 after all three adjustments.
WITH restored AS (
    SELECT f.line_id, override_usd, freight_bleed_usd, unearned_usd,
           pocket_revenue + override_usd + freight_bleed_usd + unearned_usd AS adjusted,
           p.p10 * quantity AS target
    FROM fact_order_lines f JOIN peer_prices p ON f.line_id = p.line_id
), residual AS (
    SELECT restored.*, CASE WHEN target > adjusted
           THEN CAST(ROUND((target - adjusted) * 100) AS BIGINT) / 100.0 ELSE 0 END AS floor_usd
    FROM restored
)
SELECT line_id, override_usd, freight_bleed_usd, unearned_usd, floor_usd,
       override_usd + freight_bleed_usd + unearned_usd + floor_usd AS recovery_usd
FROM residual;
