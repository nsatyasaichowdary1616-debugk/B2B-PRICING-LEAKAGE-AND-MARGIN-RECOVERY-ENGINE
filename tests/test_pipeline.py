from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

import pandas as pd
import pytest

from src.config import DATA, ROOT
from src.generate_data import generate
from src.load_and_clean import DEDUCTIONS, check_waterfall, load


@pytest.fixture(scope="module")
def sample():
    with TemporaryDirectory(dir=ROOT) as folder:
        path = Path(folder)
        generate(60000, 42, path)
        load(path, path / "test.db", path)
        with closing(sqlite3.connect(path / "test.db")) as conn:
            fact = pd.read_sql("SELECT * FROM fact_order_lines ORDER BY line_id", conn)
        yield path, fact


def test_determinism(sample):
    path, _ = sample
    generate(60000, 42, path / "repeat")
    for name in ["order_lines", "dim_customers", "dim_sales_reps", "dim_products"]:
        assert (path / f"{name}.csv").read_bytes() == (path / "repeat" / f"{name}.csv").read_bytes()


def test_waterfall(sample):
    _, x = sample
    check_waterfall(x)
    expected = x.gross_list_revenue - x[DEDUCTIONS].sum(axis=1) - x.cogs_usd
    assert (x.pocket_margin - expected).abs().le(.01).all()


def test_valid_lines(sample):
    _, x = sample
    assert x.line_id.is_unique and x.quantity.gt(0).all()
    assert x[DEDUCTIONS].ge(0).all().all()
    assert x.invoice_discount_usd.le(x.gross_list_revenue).all()


def test_price_revision(sample):
    _, x = sample
    prices = pd.read_csv(DATA / "dim_price_list.csv")
    for date in ["2025-06-30", "2025-07-01"]:
        day = x[x.order_date == date]
        rates = prices[date == prices.effective_end_date] if date.endswith("30") else prices[
            date == prices.effective_start_date]
        assert len(day) > 0
        for field in ["unit_list_price", "unit_cogs"]:
            assert day[field].eq(day.sku_id.map(rates.set_index("sku_id")[field])).all()


def test_flags(sample):
    path, x = sample
    y = x.merge(pd.read_csv(path / "dim_customers.csv"), on="customer_id")
    y = y.merge(pd.read_csv(path / "dim_products.csv"), on="sku_id")
    policy = pd.read_csv(DATA / "dim_discount_policy.csv")
    y = y.merge(policy, on=["segment", "category"], suffixes=("", "_expected"))
    assert len(y) == len(x) and y.policy_id.eq(y.policy_id_expected).all()
    cap = (y.gross_list_revenue * y.discount_cap_rate_expected).round(2)
    assert y.unauthorized_override.eq(y.invoice_discount_usd > cap).all()
    assert y.unearned_discount.eq((y.days_to_pay > 10) & (y.payment_discount_usd > 0)).all()
    small = y.invoice_revenue < y.freight_free_min_usd_expected
    assert y.freight_bleed.eq(small & (y.freight_absorbed_usd > 0)).all()


def test_quarantine_and_tie_out(sample):
    path, x = sample
    raw = pd.read_csv(path / "order_lines.csv")
    bad = pd.read_csv(path / "bad_rows.csv")
    reasons = ["duplicate_line_id", "negative_or_zero_qty", "unknown_sku_id",
               "invalid_order_date", "excess_invoice_discount"]
    assert bad.failure_reason.value_counts().to_dict() == dict.fromkeys(reasons, 60)
    assert len(raw) == len(x) + len(bad)
    assert abs(raw.gross_list_revenue.sum() - x.gross_list_revenue.sum()
               - bad.gross_list_revenue.sum()) <= .01


def test_double_reload(sample):
    path, x = sample
    previous = (path / "bad_rows.csv").read_bytes()
    load(path, path / "test.db", path)
    with closing(sqlite3.connect(path / "test.db")) as conn:
        again = pd.read_sql("SELECT * FROM fact_order_lines ORDER BY line_id", conn)
    pd.testing.assert_frame_equal(x, again, check_exact=True)
    assert previous == (path / "bad_rows.csv").read_bytes()
