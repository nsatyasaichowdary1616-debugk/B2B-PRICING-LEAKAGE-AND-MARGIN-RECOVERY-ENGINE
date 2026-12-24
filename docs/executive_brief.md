# Margin recovery | Commercial leadership brief

**Decision requested** — Approve a review of discount exceptions and a controlled price-floor pilot. Hold off on booking the modeled gain until the pilot shows how customers respond.

## What the invoice misses

Across 59,700 accepted lines, invoice margin was $50.19M. Pocket margin fell to $34.04M, or 19.99% of pocket revenue. Four accounts generated a combined $2.63M loss despite positive invoice margins. Account 3 illustrates why contract reviews matter. Its margin went from 20.35% on the invoice to −18.45% after concessions and service costs.

## Where to act

| Owner | Action | Modeled recovery |
|---|---|---:|
| Sales operations | Check approvals on 4,690 over-cap lines | $690,271.72 |
| Logistics | Enforce minimums on 11,334 freight exceptions | $313,521.00 |
| Finance | Review 2,368 late payments with discounts | $145,575.36 |
| Pricing | Test a peer floor on remaining shortfalls | $2,422,294.59 |

The model restores separate charges before testing the remaining gap to the bottom-decile price for each SKU and segment. Full recovery would add **$3,571,662.67** and bring margin to **$37,610,784.49** at unchanged volume and cost. Track win rate and retained margin during the pilot. Review the loss-making contracts separately without adding their losses to recovery.

Raw B2B order lines are deterministic synthetic data modeled on classic Pocket Price Waterfall economics. No private company records are used. Rates are illustrative. [Source metrics](kpi_snapshot.json)

## Resume bullets

- Built a Python and SQLite audit that reconciled $199.71M of booked list revenue and isolated 300 invalid order lines.
- Used SQL to compare invoice and pocket margins across 500 customers, identifying 4 accounts with $2.63M in combined losses.
- Modeled $3.57M in potential recovery and prepared Power BI measures to test discount, freight and payment policies.

## 60-second interview pitch

“I wanted to find out why a sale that looks profitable on the invoice can still lose money. I generated 60,000 synthetic B2B lines and matched each sale to the price and cost in effect that day. I set aside 300 flawed records and checked that their dollars plus the clean dollars matched the original total.

Then I used SQL to subtract rebates, freight, payment discounts, returns and service costs. Four accounts went from positive invoice margins to a combined $2.63 million loss.

I estimated what enforcing the existing rules could recover. Before raising any price to its peer floor, I subtracted the improvement already counted. That left a total opportunity of $3.57 million. I would test it with a small group of customers and track whether higher prices cost us sales.”
