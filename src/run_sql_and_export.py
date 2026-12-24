"""Run numbered analyses in order and publish a compact Power BI model."""
from contextlib import closing
import json
import sqlite3
from tempfile import TemporaryDirectory
from pathlib import Path

import pandas as pd

from .config import DATA, DB, RAW, ROOT

REPORTS = ["waterfall_summary", "rep_audit", "mirage_accounts", "peer_prices", "recovery"]
DIMS = ["dim_customer", "dim_product", "dim_sales_rep", "dim_discount_policy", "dim_date"]
DOCS = ROOT / "docs"
EXPORT = DATA / "powerbi"


def run_sql(conn):
    files = sorted((ROOT / "sql").glob("0[1-5]_*.sql"))
    with conn:
        conn.execute("BEGIN")
        for name, path in zip(REPORTS, files, strict=True):
            conn.execute(f"DROP TABLE IF EXISTS {name}")
            conn.execute(f"CREATE TABLE {name} AS " + path.read_text())
            print(path.name, conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0])
        for table in ["peer_prices", "recovery"]:
            conn.execute(f"CREATE UNIQUE INDEX {table}_key ON {table}(line_id)")


def export(conn):
    fact = pd.read_sql("""
        SELECT f.*, p.median_price, p.p10, p.p25, p.below_floor, r.floor_usd
        FROM fact_order_lines f JOIN peer_prices p ON f.line_id=p.line_id
        JOIN recovery r ON f.line_id=r.line_id ORDER BY f.line_id
    """, conn)
    if len(fact) != conn.execute("SELECT COUNT(*) FROM fact_order_lines").fetchone()[0]:
        raise ValueError("Incomplete export")
    fact = fact.drop(columns=["discount_cap_rate", "freight_free_min_usd",
                              "unit_list_price", "unit_cogs", "shipping_method"])
    EXPORT.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=DATA) as folder:
        stage = Path(folder)
        fact.round(4).to_csv(stage / "fact_order_lines.csv", index=False)
        for name in DIMS:
            frame = pd.read_sql(f"SELECT * FROM {name} ORDER BY 1", conn)
            frame.to_csv(stage / f"{name}.csv", index=False)
        size = sum(p.stat().st_size for p in stage.iterdir())
        if size >= 15_000_000:
            raise ValueError("Power BI model exceeds 15 MB")
        for path in stage.iterdir():
            path.replace(EXPORT / path.name)
    return fact, size


def snapshot(conn, fact, size):
    raw = pd.read_csv(RAW / "order_lines.csv")
    bad = pd.read_csv(DATA / "quarantine/bad_rows.csv")
    summary = pd.read_sql("SELECT * FROM waterfall_summary WHERE period='Overall'", conn)
    accounts = pd.read_sql("SELECT * FROM mirage_accounts ORDER BY margin", conn)
    reps = pd.read_sql("SELECT * FROM rep_audit ORDER BY excess DESC, rep_id LIMIT 5", conn)
    levers = fact[["override_usd", "freight_bleed_usd", "unearned_usd", "floor_usd"]].sum()
    k = {
        "raw_lines": len(raw), "clean_lines": len(fact), "quarantined": len(bad),
        "raw_gross": round(float(raw.gross_list_revenue.sum()), 2),
        "rejected_gross": round(float(bad.gross_list_revenue.sum()), 2),
        "csv_bytes": size, "months": fact.order_date.str[:7].nunique(),
        "skus": fact.sku_id.nunique(), "customers": fact.customer_id.nunique(),
        "waterfall": summary.round(2).to_dict("records")[0],
        "mirages": accounts.round(2).to_dict("records"), "mirage_count": len(accounts),
        "mirage_loss": round(float(-accounts.margin.sum()), 2),
        "top_reps": reps.round(2).to_dict("records"),
        "counts": fact[["unauthorized_override", "freight_bleed", "unearned_discount",
                        "below_floor"]].sum().to_dict(),
        "levers": levers.round(2).to_dict(), "recovery": round(float(levers.sum()), 2),
        "projected_margin": round(float(fact.pocket_margin.sum() + levers.sum()), 2)
    }
    w = k["waterfall"]
    if abs(k["raw_gross"] - w["list_usd"] - k["rejected_gross"]) > .01:
        raise ValueError("Run the loader again before exporting")
    DOCS.mkdir(exist_ok=True)
    (DOCS / "kpi_snapshot.json").write_text(json.dumps(k, indent=2, allow_nan=False) + "\n")
    counts = bad.failure_reason.value_counts().sort_index()
    reasons = "\n".join(f"| {reason} | {count} |" for reason, count in counts.items())
    audit = f"""# Data quality audit

Raw B2B order lines are deterministic synthetic data modeled on classic Pocket Price
Waterfall economics. No private company records are used. Rates are illustrative.

The generator preserves booked gross before injecting faults. The loader keeps the
first occurrence of each line ID, checks effective dates and segment/category rules,
and sends failed lines to [quarantine](../data/quarantine/bad_rows.csv) with their
first failure reason. No rejected amounts enter the published star.

| Injected fault detected | Lines rejected |
|---|---:|
{reasons}

**Rows**  {len(raw):,} raw = {len(fact):,} clean + {len(bad):,} rejected

**Booked gross**  ${k['raw_gross']:,.2f} = ${w['list_usd']:,.2f} + ${k['rejected_gross']:,.2f}

Every clean line must reconcile within one cent before publication. Prices and costs
change July 1, 2025. Each order has one line. Freight eligibility uses the original
invoice, and payment discounts taken after day 10 are unearned.
"""
    (DOCS / "data_quality_audit.md").write_text(audit)
    print(f"Pocket margin ${w['margin']:,.2f} | Recovery ${k['recovery']:,.2f} | {size:,} bytes")


def main():
    with closing(sqlite3.connect(DB)) as conn:
        run_sql(conn)
        snapshot(conn, *export(conn))


if __name__ == "__main__":
    main()
