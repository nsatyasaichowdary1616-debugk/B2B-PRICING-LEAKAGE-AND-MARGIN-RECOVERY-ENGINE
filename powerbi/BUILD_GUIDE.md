# Build the pricing report in Power BI Desktop

## Import and connect

1. Open a blank report. Under **File → Options and settings → Options → Current File → Data Load**, clear **Auto date/time**. Under **Relationships**, disable automatic relationship detection.
2. Choose **Home → Get data → Text/CSV** for each of the six files in [data/powerbi](../data/powerbi). Choose **Transform Data**. Keep the file stems as table names. Use comma delimiters and English (United States) locale for decimal points.
3. In Power Query, set both order_date fields to Date and month to Text. Use Whole Number for IDs, quantities, flags and days_to_pay. Set dollar amounts and price fields to Fixed decimal number, discount_cap_rate to Decimal number and labels to Text. Choose **Close & Apply**.
4. In **Model view → Manage relationships → New**, create the active relationships below. Use **One to many (1:*)** and **Single** from each dimension to the fact. Remove any extra inferred relationships.

| One side | Many side |
|---|---|
| dim_customer[customer_id] | fact_order_lines[customer_id] |
| dim_product[sku_id] | fact_order_lines[sku_id] |
| dim_sales_rep[rep_id] | fact_order_lines[rep_id] |
| dim_discount_policy[policy_id] | fact_order_lines[policy_id] |
| dim_date[order_date] | fact_order_lines[order_date] |

5. Select dim_date, then **Table tools → Mark as date table**. Choose order_date. Sort month ascending. Use customer segment and product category from their own dimensions.

## Set up the controls and measures

1. On page 3, use **Modeling → New parameter → Numeric range** three times. Name them exactly `Override Compliance %`, `Freight Rule Enforcement %` and `Unearned Discount Recovery %`. Select Whole number, minimum 0, maximum 100, increment 1, default 0 and **Add slicer to this page**. Keep all three tables disconnected and use single-value sliders. Values are percentage points.
2. Select fact_order_lines → **New measure**. Paste one blank-line-separated definition at a time from [measures.dax](measures.dax), in order. Use the comment headings for **Properties → Display folder**. Format amounts as USD with two decimals, percentage measures as Percentage and Peer Price Index as Decimal with three places. An index below 1 means sales realized less than the quantity-weighted peer benchmark.
3. The sliders restore only the selected shares of the three charges at fixed volume and cost. Recovered dollars increase both pocket revenue and margin. Full Potential Margin always includes all three charges plus the remaining annual SKU/segment P10 gap. Never add that full estimate to the slider result.

## Arrange three 16:9 pages

Use **Insert → Slicer** for dim_date month, dim_customer segment and dim_product category. Use **View → Sync slicers** across pages. Keep month selection contiguous for prior-month comparisons.

### 1 · Where does the list price go?

- Top row of cards — Gross List Revenue, Invoice Revenue, Pocket Revenue and Pocket Margin $.
- Left — clustered bar **Review the largest concessions**. Add Invoice Discount $, Rebates $, Freight $, Payment Discounts $ and Returns $ as values. Keep all deductions positive.
- Right — line chart **Investigate monthly margin declines** with month on X, Pocket Margin $ on Y and MoM Pocket Margin Delta % as tooltip. Add Leakage % of List as a card.

### 2 · Which deals need review?

- Top — clustered bar **Reprice loss-making accounts** with customer_id as category and both margin percentages as values. Set visual filter Margin Mirage equal to 1.
- Bottom left — matrix **Coach reps on excess discounts** with sales rep region and rep_id as rows and Unauthorized Override $ as value. Sort descending by dollars.
- Bottom right — table **Check deals below peers** with line_id, sku_name, segment and Peer Price Index. Filter fact_order_lines[below_floor] to 1. Annual peer prices remain fixed under slicers.

### 3 · How much could we recover?

- Top — the three sliders. Center — cards for Recovered $, Projected Pocket Margin $ and Projected Pocket Margin %.
- Bottom — matrix **Prioritize policy changes** by category with three charge measures and Residual Floor Lift $. Place Full Potential Margin $ beside it as a separate fixed benchmark.

## Check against SQLite

Clear filters, set all sliders to zero and set card **Display units → None**. Compare with the Overall row of waterfall_summary and the sum of recovery_usd in recovery.

| Measure | Expected USD |
|---|---:|
| Gross List Revenue | 198,657,646.00 |
| Invoice Revenue | 182,208,701.42 |
| Pocket Revenue | 170,322,425.85 |
| Pocket Margin $ | 34,039,121.82 |
| Full Recovery $ | 3,571,662.67 |

At zero, projected margin equals actual margin. At 100 on every slider, the difference between full potential and projected margin should equal Residual Floor Lift $.
