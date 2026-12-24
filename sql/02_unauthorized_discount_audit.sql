-- Rank reps by the portion above their approved discount.
WITH reps AS (
    SELECT r.region, f.rep_id, SUM(unauthorized_override) AS overrides,
           SUM(override_usd) AS excess
    FROM fact_order_lines f JOIN dim_sales_rep r ON f.rep_id = r.rep_id
    GROUP BY r.region, f.rep_id
)
SELECT reps.*, DENSE_RANK() OVER (PARTITION BY region ORDER BY excess DESC) AS region_rank,
       DENSE_RANK() OVER (ORDER BY excess DESC) AS company_rank
FROM reps ORDER BY excess DESC, rep_id;
