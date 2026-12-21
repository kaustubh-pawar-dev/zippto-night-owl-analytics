from dataclasses import replace

import pandas as pd
import pytest

from src.config import load_settings
from src.pipeline import run_pipeline

REAL = load_settings()


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """Run the full pipeline once into a temporary folder."""
    if not REAL.raw_zip.exists():
        pytest.skip("dataset not available")
    root = tmp_path_factory.mktemp("pipeline")
    settings = replace(
        REAL,
        raw_dir=root / "raw",
        processed_dir=root / "processed",
        quality_output_dir=root / "out",
    )
    summary = run_pipeline(
        settings, root / "data_dictionary.md", root / "data_quality_report.md"
    )
    return settings, summary, root


def test_table_row_counts(built):
    _, summary, _ = built
    assert summary["row_counts"] == {
        "fact_orders": 325642,
        "dim_customers": 42000,
        "dim_stores": 28,
        "dim_riders": 240,
        "dim_rider_cost": 24,
    }
    assert summary["launch_date"] == "2026-09-28"


def test_periods_and_night_flags_agree(built):
    settings, _, _ = built
    orders = pd.read_parquet(settings.processed_dir / "fact_orders.parquet")
    before = orders[orders["period"] == "pre_launch"]
    after = orders[orders["period"] == "post_launch"]

    assert not before["is_night"].any()
    assert orders.loc[orders["is_night"], "store_night_enabled"].all()
    assert before["experiment_week"].isna().all()
    assert set(after["experiment_week"]) == set(range(1, 9))


def test_money_matches_reconciliation(built):
    settings, _, _ = built
    orders = pd.read_parquet(settings.processed_dir / "fact_orders.parquet")
    steps = pd.read_csv(settings.quality_output_dir / "reconciliation.csv")

    assert orders["gmv"].astype(float).sum() == pytest.approx(
        steps["gmv_after"].iloc[-1]
    )
    assert orders["refund_amount"].astype(float).sum() == pytest.approx(
        -steps["gmv_removed"].iloc[-1]
    )


def test_dictionary_covers_every_table(built):
    _, _, root = built
    text = (root / "data_dictionary.md").read_text(encoding="utf-8")
    assert text.count("\n## ") == 5


def test_independent_check_matches(built):
    settings, _, _ = built
    check = pd.read_csv(settings.quality_output_dir / "independent_check.csv")
    assert len(check) == 5
    assert check["match"].all()


def test_issue_log_reconciles(built):
    settings, _, root = built
    log = pd.read_csv(settings.quality_output_dir / "issue_log.csv")
    log = log.set_index("check_id")
    removed = log.loc[["DQ01", "DQ02", "DQ11", "DQ07"]]

    assert len(log) == 6
    assert (removed["rows_before"] - removed["rows_affected"]).equals(
        removed["rows_after"]
    )
    assert (root / "data_quality_report.md").exists()
