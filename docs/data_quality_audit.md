# Data quality audit

Raw B2B order lines are deterministic synthetic data modeled on classic Pocket Price
Waterfall economics. No private company records are used. Rates are illustrative.

The generator preserves booked gross before injecting faults. The loader keeps the
first occurrence of each line ID, checks effective dates and segment/category rules,
and sends failed lines to [quarantine](../data/quarantine/bad_rows.csv) with their
first failure reason. No rejected amounts enter the published star.

| Injected fault detected | Lines rejected |
|---|---:|
| duplicate_line_id | 60 |
| excess_invoice_discount | 60 |
| invalid_order_date | 60 |
| negative_or_zero_qty | 60 |
| unknown_sku_id | 60 |

**Rows**  60,000 raw = 59,700 clean + 300 rejected

**Booked gross**  $199,711,968.00 = $198,657,646.00 + $1,054,322.00

Every clean line must reconcile within one cent before publication. Prices and costs
change July 1, 2025. Each order has one line. Freight eligibility uses the original
invoice, and payment discounts taken after day 10 are unearned.
