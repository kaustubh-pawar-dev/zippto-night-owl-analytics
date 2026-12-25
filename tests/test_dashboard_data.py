import duckdb
import pandas as pd
import pytest

from src.config import load_settings
from src.dashboard.data_prep import (
    TABLES,
    build_dashboard_data,
    load_config,
    pseudonymise,
    reconcile,
)

REAL = load_settings()
FORBIDDEN_COLUMNS = {"customer_id", "order_id", "rider_id", "promo_code",
                     "created_at_utc", "created_at_ist"}


def test_pseudonyms_are_repeatable_short_and_hide_the_original():
    ids = pd.Series(["C000001", "C000002", "C000001"])
    first = pseudonymise(ids, "salt-a")

    assert first.tolist() == pseudonymise(ids, "salt-a").tolist()
    assert first.iloc[0] == first.iloc[2] != first.iloc[1]
    assert set(first.str.len()) == {12}
    assert not first.str.contains("C0000").any()
    assert first.iloc[0] != pseudonymise(ids, "salt-b").iloc[0]


def tiny_connection(cube_gmv: float, night_rows: int):
    """Two source orders (one at night) and a cube that should add up to them."""
    con = duckdb.connect()
    con.execute("CREATE TABLE orders AS "
                "SELECT 100.0::DOUBLE AS gmv, 22.0::DOUBLE AS net_revenue, "
                "10.0::DOUBLE AS contribution_margin, TRUE AS is_night "
                "UNION ALL SELECT 0.0, 0.0, 0.0, FALSE")
    con.execute(f"CREATE TABLE dash_cube AS SELECT 2 AS orders, {cube_gmv}::DOUBLE AS gmv, "
                "22.0::DOUBLE AS net_revenue, 10.0::DOUBLE AS contribution_margin")
    con.execute(f"CREATE TABLE dash_night_orders AS SELECT range AS x FROM range({night_rows})")
    return con


def test_reconcile_accepts_matching_totals():
    assert reconcile(tiny_connection(100.0, 1))["orders"] == 2


def test_reconcile_rejects_a_cube_that_drifted():
    with pytest.raises(ValueError, match="gmv"):
        reconcile(tiny_connection(99.0, 1))


def test_reconcile_rejects_missing_night_orders():
    with pytest.raises(ValueError, match="Night orders"):
        reconcile(tiny_connection(100.0, 0))


@pytest.mark.skipif(not (REAL.processed_dir / "fact_order_economics.parquet").exists(),
                    reason="pipeline outputs not available")
def test_real_dashboard_data(tmp_path):
    summary = build_dashboard_data(REAL, tmp_path)

    assert summary["rows"] == {"dash_cube": 110852, "dash_store_night": 896,
                               "dash_customer_band": 287242, "dash_night_orders": 30596}
    assert summary["reconciliation"]["orders"] == 325642
    assert sum(summary["megabytes"].values()) < load_config()["max_total_megabytes"]

    raw_customers = set(pd.read_csv(REAL.raw_dir / "customers.csv")["customer_id"])
    for table in TABLES:
        frame = pd.read_parquet(tmp_path / f"{table}.parquet")
        assert not FORBIDDEN_COLUMNS & set(frame.columns), table
        for column in frame.columns:
            if column.endswith("_key"):
                assert not raw_customers & set(frame[column].astype(str)), column
    assert (tmp_path / "manifest.json").exists()
