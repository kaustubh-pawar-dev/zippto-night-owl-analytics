import duckdb
import pandas as pd
import pytest

from src.economics.store_nights import SQL_PATH, check_allocation


@pytest.fixture
def con():
    """One night store, two nights: two orders on the first, none on the second."""
    orders = pd.DataFrame({
        "order_id": ["O1", "O2", "DAY"],
        "store_night_id": ["S1_2026-09-28", "S1_2026-09-28", None],
        "order_date": pd.to_datetime(
            ["2026-09-28", "2026-09-28", "2026-09-29"]
        ).date,
        "is_night": [True, True, False],
        "is_delivered": [True, True, True],
        "contribution_margin": [60.0, 40.0, 90.0],
    })
    stores = pd.DataFrame({
        "store_id": ["S1", "S2"],
        "city": ["Mumbai", "Mumbai"],
        "night_enabled": [True, False],
    })
    connection = duckdb.connect()
    connection.register("fact_order_economics", orders)
    connection.register("dim_stores", stores)
    connection.register("store_params", pd.DataFrame({"night_store_cost": [2300.0]}))
    connection.execute(SQL_PATH.read_text(encoding="utf-8"))
    yield connection
    connection.close()


def test_zero_order_night_keeps_its_cost(con):
    summary = check_allocation(con)

    assert summary["store_nights"] == 2
    assert summary["zero_order_store_nights"] == 1
    assert summary["allocated_store_cost"] == 2300
    assert summary["unallocated_store_cost"] == 2300
    assert summary["fully_loaded_cm"] == 100 - 4600


def test_cost_is_shared_equally(con):
    rows = con.execute(
        "SELECT order_id, allocated_store_cost, fully_loaded_cm "
        "FROM fact_night_order_allocation ORDER BY order_id"
    ).fetchall()
    assert rows == [("O1", 1150.0, -1090.0), ("O2", 1150.0, -1110.0)]


def test_lost_cost_is_detected(con):
    con.execute("DELETE FROM fact_night_order_allocation WHERE order_id = 'O1'")
    with pytest.raises(ValueError):
        check_allocation(con)
