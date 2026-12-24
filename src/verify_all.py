"""Run the local scorecard. Use --rebuild to regenerate the model first."""
import argparse
from contextlib import closing
import json
import os
import re
import sqlite3
import subprocess
import sys

import pandas as pd

from .config import DATA, DB, RAW, ROOT
from .load_and_clean import check_waterfall
from .run_sql_and_export import DIMS, DOCS, EXPORT


def check(ok, message):
    if not ok:
        raise ValueError(message)
    print("PASS", message, flush=True)


def check_files():
    files = """AGENTS.md README.md .gitignore requirements.txt src/__init__.py src/config.py
    src/generate_data.py src/load_and_clean.py src/run_sql_and_export.py
    src/generate_preview_charts.py src/verify_all.py tests/test_pipeline.py
    data/dim_price_list.csv data/dim_discount_policy.csv data/quarantine/bad_rows.csv
    docs/data_quality_audit.md docs/kpi_snapshot.json docs/executive_brief.md
    docs/assets/01_pocket_price_waterfall.png docs/assets/02_margin_mirage_accounts.png
    docs/assets/03_recovery_levers_and_hotspots.png powerbi/BUILD_GUIDE.md powerbi/measures.dax
    sql/01_price_waterfall_summary.sql sql/02_unauthorized_discount_audit.sql
    sql/03_margin_mirage_accounts.sql sql/04_peer_price_dispersion.sql
    sql/05_margin_recovery_simulation.sql""".split()
    required = [ROOT / name for name in files] + [DB, RAW / "order_lines.csv"]
    required += [RAW / f"dim_{name}s.csv" for name in ("customer", "product", "sales_rep")]
    required += [EXPORT / f"{name}.csv" for name in DIMS + ["fact_order_lines"]]
    missing = [p.name for p in required if not p.is_file() or
               (p.name != "__init__.py" and not p.stat().st_size)]
    if missing:
        raise ValueError(f"Missing or empty {missing}. Use --rebuild for generated files.")
    check(True, f"{len(required)} required files")
    check((ROOT / "README.md").read_text().count('```mermaid') == 3, "3 Mermaid blocks")


def check_data(k):
    raw = pd.read_csv(RAW / "order_lines.csv")
    bad = pd.read_csv(DATA / "quarantine/bad_rows.csv")
    with closing(sqlite3.connect(DB)) as conn:
        fact = pd.read_sql("SELECT * FROM fact_order_lines ORDER BY line_id", conn)
        recovery = conn.execute("SELECT SUM(recovery_usd) FROM recovery").fetchone()[0]
        for table in DIMS:
            dim = pd.read_sql(f"SELECT * FROM {table} ORDER BY 1", conn)
            pd.testing.assert_frame_equal(dim, pd.read_csv(EXPORT / f"{table}.csv"))
    check(len(raw) == k["raw_lines"] == len(fact) + len(bad)
          and len(fact) == k["clean_lines"] and fact.line_id.is_unique
          and bad.failure_reason.notna().all(),
          f"{len(raw):,} raw = {len(fact):,} unique clean + {len(bad):,} rejected")
    total, good, rejected = [x.gross_list_revenue.sum() for x in (raw, fact, bad)]
    check(abs(total - good - rejected) <= .01 and good == k["waterfall"]["list_usd"],
          f"Gross ${total:,.2f} = ${good:,.2f} + ${rejected:,.2f}")
    check_waterfall(fact)
    check(fact.quantity.gt(0).all() and fact.invoice_revenue.ge(0).all(),
          "All line identities, quantities and invoice bounds")
    csv = pd.read_csv(EXPORT / "fact_order_lines.csv")
    size = sum(p.stat().st_size for p in EXPORT.rglob("*") if p.is_file())
    common = fact.columns.intersection(csv.columns)
    pd.testing.assert_frame_equal(fact[common], csv[common], check_dtype=False, rtol=0, atol=.0001)
    check(size == k["csv_bytes"] < 15_000_000, f"Six Power BI tables, {size:,} bytes")
    levers = csv[list(k["levers"])].sum()
    check(levers.round(2).to_dict() == k["levers"] and round(recovery, 2) == k["recovery"]
          and round(fact.pocket_margin.sum(), 2) == k["waterfall"]["margin"]
          and round(fact.pocket_margin.sum()+levers.sum(), 2) == k["projected_margin"],
          f"SQLite, CSV and snapshot agree on ${recovery:,.2f} recovery")


def scan():
    pattern = re.compile(rb"AKIA[A-Z0-9]{16}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_\w{30,}|"
                         rb"-----BEGIN (?:RSA |EC )?PRIVATE KEY-----|"
                         rb"(?i:(?:api_key|password|token|secret)\s*[:=]\s*['\"][^'\"]{8,})")
    for path in ROOT.rglob("*"):
        if set(path.relative_to(ROOT).parts) & {".venv", ".git", ".mplconfig", "__pycache__",
                                               ".pytest_cache"}:
            continue
        if path.is_file() and not path.is_symlink() and path.suffix not in {".db", ".png"}:
            if pattern.search(path.read_bytes()):
                raise ValueError(f"Possible secret in {path.name}")
    check(True, "Basic project secret scan")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    if args.rebuild:
        for module in ["generate_data", "load_and_clean", "run_sql_and_export", "generate_preview_charts"]:
            subprocess.run([sys.executable, "-m", "src." + module], cwd=ROOT, check=True)
    check_files()
    subprocess.run([sys.executable, "-m", "pytest", "-q", "-W", "error"], cwd=ROOT,
                   env=dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1"), check=True)
    check_data(json.loads((DOCS / "kpi_snapshot.json").read_text()))
    scan()
    print("PASS Final audit")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        sys.exit(f"FAIL {error}")
