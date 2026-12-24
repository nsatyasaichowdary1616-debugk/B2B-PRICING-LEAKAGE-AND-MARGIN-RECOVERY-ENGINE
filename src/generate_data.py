"""Generate synthetic distributor orders using illustrative B2B benchmark rates."""
import numpy as np
import pandas as pd

from .config import DATA, RAW, ROWS, SEED

REGIONS = ["East", "West", "North", "South"]


def dimensions(rng, prices):
    customers = pd.DataFrame({
        "customer_id": np.arange(1, 501),
        "segment": rng.choice(["Enterprise", "Mid-Market", "SMB"], 500,
                              p=[0.15, 0.35, 0.50]),
        "region": rng.choice(REGIONS, 500),
        "industry": rng.choice(["Retail", "Finance", "Health", "Manufacturing"], 500),
    })
    customers.loc[:3, "segment"] = "Enterprise"
    reps = pd.DataFrame({
        "rep_id": np.arange(1, 41),
        "region": np.repeat(REGIONS, 10),
        "tenure_band": np.tile(["Under 1 year"] * 2 + ["1-3 years"] * 4
                               + ["4+ years"] * 4, 4),
    })
    products = prices[["sku_id", "category", "sku_name"]].drop_duplicates()
    return customers, reps, products


def sample_orders(rng, n, customers, products, prices, policy):
    # Four large accounts buy frequently. Four best sellers lead order volume.
    customer_weights = np.where(customers.customer_id <= 4, 6, 1)
    sku_weights = np.where(products.sku_id.isin([1, 7, 13, 19]), 4, 1)
    orders = pd.DataFrame({
        "line_id": np.arange(1, n + 1),
        "order_date": pd.Timestamp("2025-01-01") + pd.to_timedelta(
            rng.integers(365, size=n), unit="D"),
        "customer_id": rng.choice(customers.customer_id, n,
                                  p=customer_weights / customer_weights.sum()),
        "sku_id": rng.choice(products.sku_id, n, p=sku_weights / sku_weights.sum()),
    })
    orders = orders.merge(customers, on="customer_id", validate="m:1")
    region = pd.Categorical(orders.region, categories=REGIONS).codes
    orders["rep_id"] = region * 10 + rng.integers(1, 11, n)

    matches = orders.merge(prices, on="sku_id")
    active = matches.order_date.between(matches.effective_start_date,
                                        matches.effective_end_date)
    orders = matches.loc[active].sort_values("line_id")
    if len(orders) != n or not orders.line_id.is_unique:
        raise ValueError("Each order needs exactly one active price")
    orders = orders.merge(policy, on=["segment", "category"], how="left", validate="m:1")
    if orders.policy_id.isna().any():
        raise ValueError("Missing discount policy")
    return orders


def commercial_terms(rng, orders):
    n = len(orders)
    mirage = orders.customer_id <= 4
    quantity = rng.integers(1, 10, n) + np.where(mirage, 12, 0)
    gross = orders.unit_list_price * quantity
    cap = orders.discount_cap_rate

    # New East and West reps quote close to the cap on best sellers.
    aggressive = orders.rep_id.isin([1, 2, 11, 12]) & orders.sku_id.isin([1, 7, 13, 19])
    normal = cap * rng.uniform(0.25, 0.78, n)
    rate = np.where(aggressive | mirage, cap * 0.98, normal)
    override = rng.random(n) < np.where(aggressive, 0.30, 0.07)
    rate = np.where(override, cap + rng.uniform(0.02, 0.07, n), rate)
    discount = (gross * rate).round(2)
    invoice = gross - discount

    expedited = rng.random(n) < 0.22
    eligible = invoice >= orders.freight_free_min_usd
    absorbed = eligible | mirage | (rng.random(n) < 0.32)
    shipping = (10 + quantity * 2.5) * np.where(expedited, 2.2, 1)
    freight = np.where(absorbed, shipping, 0).round(2)
    days = rng.integers(5, 46, n)
    early = days <= 10
    taken = early | (rng.random(n) < 0.047)
    payment = np.where(taken, invoice * 0.02, 0).round(2)

    # Special contracts combine volume rebates, frequent returns and onsite service.
    rebate_rate = orders.segment.map({"Enterprise": 0.045, "Mid-Market": 0.025, "SMB": 0.01})
    rebate = (invoice * np.where(mirage, 0.125, rebate_rate)).round(2)
    returned = rng.random(n) < np.where(mirage, 0.35, 0.04)
    credit = (invoice * returned * rng.uniform(0.10, 0.40, n)).round(2)
    service = (6 + invoice * np.where(mirage, 0.085, 0.012)).round(2)

    lines = orders[["line_id", "order_date", "customer_id", "sku_id", "rep_id"]].copy()
    lines["quantity"] = quantity
    lines["gross_list_revenue"] = gross
    lines["invoice_discount_usd"] = discount
    lines["rebate_accrual_usd"] = rebate
    lines["shipping_method"] = np.where(expedited, "Expedited", "Standard")
    lines["freight_absorbed_usd"] = freight
    lines["days_to_pay"] = days
    lines["payment_discount_usd"] = payment
    lines["returns_credit_usd"] = credit
    lines["cost_to_serve_usd"] = service
    return lines


def inject_errors(rng, lines):
    # Preserve booked gross even if the quantity or lookup key is damaged.
    n = len(lines)
    count = round(n * 0.005)
    indices = rng.choice(np.arange(n // 2, n), count, replace=False)
    qty, sku, date, duplicate, discount = np.array_split(indices, 5)
    lines.loc[qty, "quantity"] *= -1
    lines.loc[sku, "sku_id"] = 9999
    lines.loc[date, "order_date"] = pd.NaT
    lines.loc[duplicate, "line_id"] = np.arange(1, len(duplicate) + 1)
    lines.loc[discount, "invoice_discount_usd"] = lines.loc[discount, "gross_list_revenue"] + 1
    return indices


def generate(n=ROWS, seed=SEED, output=RAW):
    if n < 1:
        raise ValueError("B2B_ROWS must be positive")
    rng = np.random.default_rng(seed)
    prices = pd.read_csv(DATA / "dim_price_list.csv",
                         parse_dates=["effective_start_date", "effective_end_date"])
    policy = pd.read_csv(DATA / "dim_discount_policy.csv")
    customers, reps, products = dimensions(rng, prices)
    orders = sample_orders(rng, n, customers, products, prices, policy)
    lines = commercial_terms(rng, orders)
    dirty = inject_errors(rng, lines)
    output.mkdir(parents=True, exist_ok=True)
    customers.to_csv(output / "dim_customers.csv", index=False)
    reps.to_csv(output / "dim_sales_reps.csv", index=False)
    products.to_csv(output / "dim_products.csv", index=False)
    lines.to_csv(output / "order_lines.csv", index=False, float_format="%.2f")

    valid = ~lines.index.isin(dirty)
    ceiling = (lines.gross_list_revenue * orders.discount_cap_rate).round(2)
    invoice = lines.gross_list_revenue - lines.invoice_discount_usd
    small = invoice < orders.freight_free_min_usd
    late = (lines.days_to_pay > 10) & (lines.payment_discount_usd > 0)
    print(f"Seed {seed} | {n:,} lines | {len(dirty):,} injected errors")
    print(f"Unaffected lines {valid.sum():,} | over cap "
          f"{(valid & (lines.invoice_discount_usd > ceiling)).sum():,} | "
          f"absorbed below minimum {(valid & small & (lines.freight_absorbed_usd > 0)).sum():,} | "
          f"late discounts {(valid & late).sum():,}")


if __name__ == "__main__":
    generate()
