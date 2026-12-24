"""Audit booked gross before publishing the SQLite star."""
from pathlib import Path
from contextlib import closing
import sqlite3
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from .config import DATA, DB, RAW

DEDUCTIONS = ["invoice_discount_usd", "rebate_accrual_usd", "freight_absorbed_usd",
              "payment_discount_usd", "returns_credit_usd", "cost_to_serve_usd"]
NUMERIC = ["line_id", "sku_id", "customer_id", "rep_id", "quantity", "days_to_pay",
           "gross_list_revenue", *DEDUCTIONS]


def read_inputs(raw):
    lines = pd.read_csv(raw / "order_lines.csv")
    missing = set(NUMERIC + ["order_date", "shipping_method"]) - set(lines)
    if missing:
        raise ValueError(f"Missing fields {sorted(missing)}")
    dims = {}
    for name, key in [("customer", "customer_id"), ("product", "sku_id"),
                      ("sales_rep", "rep_id"), ("discount_policy", "policy_id")]:
        path = DATA / "dim_discount_policy.csv" if key == "policy_id" else raw / f"dim_{name}s.csv"
        table = pd.read_csv(path)
        if table.isna().any().any() or not table[key].is_unique:
            raise ValueError(f"Invalid dimension {name}")
        dims["dim_" + name] = table
    dims["dim_price_list"] = pd.read_csv(DATA / "dim_price_list.csv")
    return lines, dims


def audit(lines, dims):
    x = lines.copy()
    for field in NUMERIC:
        x[field] = pd.to_numeric(x[field], errors="coerce")
    x["row_id"] = np.arange(len(x))
    x["order_date"] = pd.to_datetime(x.order_date, errors="coerce").dt.strftime("%Y-%m-%d")
    x = x.merge(dims["dim_customer"][["customer_id", "segment"]], how="left", on="customer_id")
    x = x.merge(dims["dim_product"][["sku_id", "category"]], how="left", on="sku_id")
    x = x.merge(dims["dim_discount_policy"], how="left", on=["segment", "category"],
                validate="m:1")

    # Match on source row so duplicate business IDs never multiply dollars.
    prices = x[["row_id", "sku_id", "order_date"]].merge(dims["dim_price_list"], on="sku_id")
    active = prices.order_date.fillna("").between(prices.effective_start_date, prices.effective_end_date)
    rates = prices.loc[active, ["row_id", "unit_list_price", "unit_cogs"]]
    x = x.merge(rates, on="row_id", how="left", validate="1:1")
    gross = x.unit_list_price * x.quantity
    reasons = np.select([
        x.line_id.duplicated(), x.quantity.le(0), x.category.isna(), x.order_date.isna(),
        x.invoice_discount_usd.gt(x.gross_list_revenue), x.segment.isna(),
        ~x.rep_id.isin(dims["dim_sales_rep"].rep_id), x.policy_id.isna(),
        x.unit_list_price.isna() | x.unit_cogs.isna(),
        ~np.isfinite(x[NUMERIC]).all(axis=1) | x.shipping_method.isna(),
        x[DEDUCTIONS].lt(0).any(axis=1) | x.days_to_pay.lt(0),
        x.quantity.mod(1).ne(0) | x.line_id.mod(1).ne(0),
        (gross - x.gross_list_revenue).abs().gt(0.001)
    ], ["duplicate_line_id", "negative_or_zero_qty", "unknown_sku_id", "invalid_order_date",
        "excess_invoice_discount", "unknown_customer", "unknown_rep", "missing_policy",
        "missing_price", "invalid_field", "negative_amount_or_days", "fractional_qty_or_id",
        "gross_mismatch"], default="")
    bad = lines.loc[reasons != ""].copy()
    bad["failure_reason"] = reasons[reasons != ""]
    clean = x.loc[reasons == ""].drop(columns=["row_id", "category", "segment"]).copy()
    clean["policy_id"] = clean.policy_id.astype(int)
    return clean, bad


def waterfall(x):
    gross = x.quantity * x.unit_list_price
    invoice = gross - x.invoice_discount_usd
    pocket = (invoice - x.rebate_accrual_usd - x.freight_absorbed_usd
              - x.payment_discount_usd - x.returns_credit_usd)
    cost = x.quantity * x.unit_cogs
    x["invoice_revenue"] = invoice.round(2)
    x["pocket_revenue"] = pocket.round(2)
    x["cogs_usd"] = cost.round(2)
    x["invoice_margin"] = (invoice - cost).round(2)
    x["pocket_margin"] = (pocket - cost - x.cost_to_serve_usd).round(2)
    cap = (gross * x.discount_cap_rate).round(2)
    x["override_usd"] = (x.invoice_discount_usd - cap).clip(lower=0).round(2)
    x["freight_bleed_usd"] = x.freight_absorbed_usd.where(invoice < x.freight_free_min_usd, 0)
    x["unearned_usd"] = x.payment_discount_usd.where(x.days_to_pay > 10, 0)
    x["unauthorized_override"] = (x.override_usd > 0).astype(int)
    x["freight_bleed"] = (x.freight_bleed_usd > 0).astype(int)
    x["unearned_discount"] = (x.unearned_usd > 0).astype(int)
    check_waterfall(x)


def check_waterfall(x):
    checks = [
        (x.gross_list_revenue, x.unit_list_price * x.quantity),
        (x.invoice_revenue, x.gross_list_revenue - x.invoice_discount_usd),
        (x.pocket_revenue, x.invoice_revenue - x[DEDUCTIONS[1:5]].sum(axis=1)),
        (x.cogs_usd, x.quantity * x.unit_cogs),
        (x.invoice_margin, x.invoice_revenue - x.cogs_usd),
        (x.pocket_margin, x.pocket_revenue - x.cogs_usd - x.cost_to_serve_usd)]
    for actual, expected in checks:
        np.testing.assert_allclose(actual, expected, rtol=0, atol=0.01, equal_nan=False)


def load(raw=RAW, db=DB, quarantine=DATA / "quarantine"):
    lines, dims = read_inputs(raw)
    clean, bad = audit(lines, dims)
    quarantine.mkdir(parents=True, exist_ok=True)
    bad.to_csv(quarantine / "bad_rows.csv", index=False)
    waterfall(clean)
    totals = []
    for frame in (lines, clean, bad):
        amounts = pd.to_numeric(frame.gross_list_revenue)
        if not np.isfinite(amounts).all():
            raise ValueError("Cannot reconcile missing or invalid booked gross")
        totals.append(round(float(amounts.sum()), 2))
    original, good, rejected = totals
    if clean.empty or len(lines) != len(clean) + len(bad) or abs(original-good-rejected) > .01:
        raise ValueError("Row or revenue reconciliation failed")
    days = pd.date_range(clean.order_date.min(), clean.order_date.max())
    dims["dim_date"] = pd.DataFrame({"order_date": days.strftime("%Y-%m-%d"),
                                     "month": days.strftime("%Y-%m")})
    db.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=db.parent) as stage:
        staged = Path(stage) / "pricing.db"
        with closing(sqlite3.connect(staged)) as conn:
            for name, table in dims.items():
                table.to_sql(name, conn, index=False)
            clean.to_sql("fact_order_lines", conn, index=False)
            conn.execute("CREATE UNIQUE INDEX line_key ON fact_order_lines(line_id)")
            conn.commit()
        staged.replace(db)
    print(f"{len(lines):,} raw = {len(clean):,} clean + {len(bad):,} quarantined")
    print(f"Gross tie-out PASS  ${original:,.2f} = ${good:,.2f} + ${rejected:,.2f}")
    return totals


if __name__ == "__main__":
    load()
