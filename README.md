# B2B Pricing Leakage & Margin Recovery Engine

**$3.57M in modeled margin recovery across 59,700 audited order lines.** Four accounts looked profitable on invoices but lost a combined $2.63M after concessions and service costs.

[Executive brief](docs/executive_brief.md) · [Verified metrics](docs/kpi_snapshot.json) · [Data quality audit](docs/data_quality_audit.md) · [Power BI guide](powerbi/BUILD_GUIDE.md)

## Business problem solved

A distributor can approve a profitable quote and still lose money on the order. This project follows each sale from list price through discounts, rebates, shipping, payment terms and returns. It then subtracts product and service costs to reveal the profit left in the seller’s pocket.

The analysis gives sales managers a list of exceptions to review and finance a way to estimate recovery without counting the same pricing gap twice. All figures come from deterministic synthetic orders.

## Key business findings

| Finding | Verified result | Commercial action |
|---|---:|---|
| Revenue lost between list and pocket | $28,335,220.15 · 14.26% of list | Separate agreed concessions from policy exceptions |
| Invoice margin → pocket margin | $50,185,532.42 → $34,039,121.82 | Review profitability after service costs |
| Pocket margin rate | 19.99% of pocket revenue | Track monthly changes |
| Margin Mirage accounts | 4 accounts · $2,629,960.69 loss | Review rebates, credits and support commitments |
| Highest over-cap total | West rep 11 · $27,157.02 | Check approval history before coaching |

### Recovery in order of application

| Step | Observed exposure | Incremental margin |
|---|---:|---:|
| Enforce discount caps | 4,690 overrides | $690,271.72 |
| Charge freight below the minimum | 11,334 lines | $313,521.00 |
| Reverse unearned payment discounts | 2,368 lines | $145,575.36 |
| Lift residual gaps to the peer floor | 5,925 lines below the original floor | $2,422,294.59 |
| **Full modeled recovery** | **Fixed volume and costs** | **$3,571,662.67** |

An order can trigger multiple rules. The first three restore distinct charges using original eligibility. The last step raises only the remaining shortfall to the annual bottom-decile unit pocket price for the same SKU and customer segment. Full enforcement would bring pocket margin to **$37,610,784.49**. The account losses above are already reflected in current margin and are never added to this estimate.

## Preview gallery

### Where the dollars go

![Waterfall from list revenue through pocket margin](docs/assets/01_pocket_price_waterfall.png)

### Which accounts need a contract review?

![Invoice and pocket margin rates for four loss-making accounts](docs/assets/02_margin_mirage_accounts.png)

### Which actions have the largest modeled impact?

![Recovery opportunities and reps with the highest excess discount dollars](docs/assets/03_recovery_levers_and_hotspots.png)

**Power BI walkthrough** · [Build the interactive report](powerbi/BUILD_GUIDE.md) with the [six import tables](data/powerbi).
<!-- Power BI GIF slot. Embed docs/assets/powerbi_walkthrough.gif here after recording. -->

## System architecture

```mermaid
flowchart LR
    A["Synthetic orders"] --> B["Python and pandas"]
    C["Dated prices and policy caps"] --> B
    B --> D["SQLite star"]
    D --> E["SQL analyses"]
    E --> F["CSV model"]
    F --> G["Power BI Desktop"]
    E --> H["KPI snapshot"]
    H --> I["Matplotlib previews"]
```

## End-to-end workflow

```mermaid
flowchart TD
    A["Generate order lines"] --> B["Match dated costs and policy"]
    B --> C{"Line valid?"}
    C -->|No| D["Quarantine with reason"]
    C -->|Yes| E["Calculate pocket margin"]
    D --> F{"Gross reconciles and formulas pass?"}
    E --> F
    F -->|No| G["Stop publication"]
    F -->|Yes| H["Publish SQLite tables"]
    H --> I["Run SQL and export"]
    I --> J["Verify outputs"]
```

## Power BI star schema

One fact row represents one accepted order line. Each dimension filters the fact in a single direction. The loader resolves effective dates before export.

```mermaid
erDiagram
    dim_customer ||--o{ fact_order_lines : buys
    dim_product ||--o{ fact_order_lines : identifies
    dim_sales_rep ||--o{ fact_order_lines : sells
    dim_discount_policy ||--o{ fact_order_lines : governs
    dim_date ||--o{ fact_order_lines : dates
    fact_order_lines {
        int line_id PK
        int customer_id FK
        int sku_id FK
        int rep_id FK
        int policy_id FK
        date order_date FK
        decimal pocket_margin
    }
    dim_customer {
        int customer_id PK
        string segment
    }
    dim_product {
        int sku_id PK
        string category
    }
    dim_sales_rep {
        int rep_id PK
        string region
    }
    dim_discount_policy {
        int policy_id PK
        decimal discount_cap_rate
    }
    dim_date {
        date order_date PK
        string month
    }
```

## Data and benchmark note

Raw B2B order lines are deterministic synthetic data modeled on classic Pocket Price Waterfall economics. No private company records are used. The [prices and costs](data/dim_price_list.csv) and [policy rates](data/dim_discount_policy.csv) are illustrative B2B benchmarks. A July 1, 2025 revision changes both price and cost.

The audit reconciled **$199,711,968.00 raw = $198,657,646.00 clean + $1,054,322.00 quarantined**. The [audit report](docs/data_quality_audit.md) lists all 300 rejected lines by reason.

| Measure | Calculation |
|---|---|
| Gross list revenue | Unit list price × quantity |
| Invoice revenue | Gross list revenue − invoice discount |
| Pocket revenue | Invoice revenue − rebates − absorbed freight − payment discounts − returns |
| Invoice margin | Invoice revenue − cost of goods sold |
| Pocket margin | Pocket revenue − cost of goods sold − cost to serve |

Deductions are stored as non-negative dollars. Revenue leakage ends at pocket revenue. Product and service costs then determine profit.

## Run locally in 3 commands

From the repository root in a POSIX shell with Python 3.11+ available as `python`, run

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m src.verify_all --rebuild
```

The last command generates inputs, audits the load, runs the [SQL analyses](sql), refreshes the CSVs and charts, and runs the tests and scorecard. For a check without rebuilding, use `python -m src.verify_all` in the activated environment. The [Power BI guide](powerbi/BUILD_GUIDE.md) covers relationships, measures, sliders and validation totals.

## Known limitations & what I'd scale next

- Each order has one line. Aggregate invoice values by order before applying real multi-line freight rules.
- Annual peer groups mix price revisions and order sizes. Compare similar volumes within each pricing period before enforcing floors.
- Recovery assumes unchanged volume and costs. Pilot price changes and measure retention, win rate and margin before rollout.
