from dataclasses import replace

import pytest

from src.cleaning.build_clean import (
    CLEAN_SQL,
    check_no_conflicts,
    check_no_order_lost,
    reconcile,
    run,
)
from src.cleaning.normalise import connect_with_raw_orders, create_staging
from src.config import load_settings

REAL = load_settings()
HEADER = (
    "order_id,customer_id,store_id,rider_id,city,created_at,source_system,status,"
    "gmv,discount,delivery_fee,promo_code,promised_minutes,delivered_minutes,is_test\n"
)


def row(order_id, gmv="100", city="Mumbai", status="DELIVERED", test="False"):
    return (
        f"{order_id},C1,S1,R1,{city},2026-10-01 10:00:00,app,{status},"
        f"{gmv},0,15,,10,9,{test}\n"
    )


def staged(tmp_path, rows):
    (tmp_path / "orders.csv").write_text(HEADER + "".join(rows), encoding="utf-8")
    con = connect_with_raw_orders(tmp_path, REAL)
    create_staging(con)
    return con


def test_duplicates_test_orders_and_refunds(tmp_path):
    rows = [
        row("O1"), row("O1"), row("O1", city="mumbai"),
        row("O1-R", gmv="-40", status="REFUNDED"),
        row("O2", gmv="1", test="True"),
        row("O3", gmv="80"), row("O3-R", gmv="-80", status="REFUNDED"),
        row("O9-R", gmv="-5", status="REFUNDED"),
    ]
    with staged(tmp_path, rows) as con:
        check_no_conflicts(con)
        con.execute(CLEAN_SQL.read_text(encoding="utf-8"))
        check_no_order_lost(con)
        table = reconcile(con)
        clean = dict(con.execute(
            "SELECT order_id, refund_amount FROM orders_clean ORDER BY order_id"
        ).fetchall())
        unmatched = con.execute("SELECT count(*) FROM unmatched_refunds").fetchone()[0]

    assert list(table["rows_removed"]) == [1, 1, 1, 3]
    assert {k: float(v) for k, v in clean.items()} == {"O1": 40.0, "O3": 80.0}
    assert unmatched == 1


def test_conflicting_duplicates_stop_the_pipeline(tmp_path):
    with staged(tmp_path, [row("O1", gmv="100"), row("O1", gmv="101")]) as con:
        with pytest.raises(ValueError):
            check_no_conflicts(con)


def test_a_lost_order_is_detected(tmp_path):
    with staged(tmp_path, [row("O1"), row("O2")]) as con:
        con.execute(CLEAN_SQL.read_text(encoding="utf-8"))
        con.execute("DELETE FROM unique_orders WHERE order_id = 'O2'")
        with pytest.raises(ValueError):
            check_no_order_lost(con)


@pytest.mark.skipif(not REAL.raw_zip.exists(), reason="dataset not available")
def test_real_cleaning(tmp_path):
    settings = replace(
        REAL,
        raw_dir=tmp_path / "raw",
        processed_dir=tmp_path / "processed",
        quality_output_dir=tmp_path / "out",
    )
    result = run(settings)
    table = result["reconciliation"]
    refunds = result["refunds"]

    assert list(table["rows_removed"]) == [1133, 2569, 900, 10005]
    assert table["rows_after"].iloc[-1] == 325642
    assert refunds["refunds"].sum() == 10005
    assert "unmatched" not in set(refunds["refund_type"])
