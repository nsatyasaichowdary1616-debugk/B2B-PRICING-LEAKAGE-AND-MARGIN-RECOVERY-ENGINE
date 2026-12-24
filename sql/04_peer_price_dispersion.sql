-- Annual SKU and segment peers. Nearest-rank P10/P25 and middle observation(s) for median.
WITH prices AS (
    SELECT f.line_id, f.sku_id, c.segment, 1.0 * f.pocket_revenue / quantity AS price
    FROM fact_order_lines f JOIN dim_customer c ON f.customer_id = c.customer_id
), ranked AS (
    SELECT prices.*,
           PERCENT_RANK() OVER (PARTITION BY sku_id, segment ORDER BY price) AS price_rank,
           ROW_NUMBER() OVER (PARTITION BY sku_id, segment ORDER BY price, line_id) AS pos,
           COUNT(*) OVER (PARTITION BY sku_id, segment) AS n
    FROM prices
), bounds AS (
    SELECT sku_id, segment, MIN(CASE WHEN pos * 10 >= n THEN price END) AS p10,
           MIN(CASE WHEN pos * 4 >= n THEN price END) AS p25,
           AVG(CASE WHEN 2 * pos BETWEEN n AND n + 2 THEN price END) AS median_price
    FROM ranked GROUP BY sku_id, segment
)
SELECT r.line_id, r.price, r.price_rank, b.p10, b.p25, b.median_price,
       CASE WHEN r.price < b.p25 THEN 1 ELSE 0 END AS below_p25,
       CASE WHEN r.price < b.p10 THEN 1 ELSE 0 END AS below_floor
FROM ranked r JOIN bounds b ON r.sku_id = b.sku_id AND r.segment = b.segment;
