from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.dashboard.city_band import city_band_table
from src.dashboard.metrics import DATA_DIR, apply_filters, load_tables, summarise

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
POST = {"period": ["post_launch"]}


@pytest.fixture(scope="module")
def tables():
    return load_tables()


def select(tables, filters):
    return tuple(apply_filters(t, filters) for t in tables)


@pytest.mark.parametrize("extra", [
    {}, {"city": ["Mumbai"]}, {"hour_band": ["00-04 Night"]}, {"hour_band": ["17-22 Evening"]},
    {"week_start": [pd.Timestamp("2026-10-05")]}, {"experiment_group": ["free_delivery"]},
    {"city": ["Hyderabad"], "hour_band": ["00-04 Night"],
     "week_start": [pd.Timestamp("2026-10-05")], "experiment_group": ["control"]},
])
def test_cells_add_up_under_filters(tables, extra):
    cube, night = select(tables, {**POST, **extra})
    table = city_band_table(cube, night)
    total = summarise(cube, night)
    assert len(table) > 0
    assert table["orders"].sum() == total["orders"]
    assert table["cm"].sum() == pytest.approx(total["cm"], abs=0.01)
    for column in ("city", "hour_band"):
        if column in extra:
            assert set(table[column]) == set(extra[column])


def test_night_cells_match_q7(tables):
    table = city_band_table(*select(tables, POST))
    cells = table[table["segment"] == "Night"].set_index("city")["cm_per_order"].round(2)
    assert cells.to_dict() == {"Bengaluru": -1.77, "Gurugram": -50.65,
                               "Hyderabad": -52.14, "Mumbai": -9.41}


def test_matches_financial_check_and_every_store_night(tables):
    cube, night = select(tables, POST)
    table = city_band_table(cube, night)
    dark = table[table["segment"] == "Night"]
    after = (dark["cm_after_refunds_per_order"] * dark["orders"]).sum()
    check = pd.read_csv(ROOT / "outputs" / "economics" / "financial_check.csv")
    assert after == pytest.approx(check.set_index("metric").loc["fully_loaded_cm", "sql_pipeline"],
                                  abs=0.01)
    stores = pd.read_parquet(DATA_DIR / "dash_store_night.parquet")
    assert night["allocated_store_cost"].sum() == pytest.approx(stores["store_cost"].sum(), abs=0.01)


@pytest.mark.skipif(not (PROCESSED / "fact_order_economics.parquet").exists(),
                    reason="processed data not available")
def test_every_cell_matches_order_level_economics(tables):
    orders = pd.read_parquet(PROCESSED / "fact_order_economics.parquet")
    orders = orders[orders["is_delivered"]
                    & (pd.to_datetime(orders["order_date"]) >= "2026-09-28")]
    allocation = pd.read_parquet(PROCESSED / "fact_night_order_allocation.parquet")
    orders = orders.merge(allocation[["order_id", "allocated_store_cost"]],
                          on="order_id", how="left")
    # Cost sheet formula: add the refunded goods margin back, then deduct store cost.
    orders["cm"] = (orders["contribution_margin"].astype(float)
                    + 0.22 * orders["refund_amount"].astype(float)
                    - orders["allocated_store_cost"].fillna(0).astype(float))
    expected = orders.groupby(["city", "hour_band"])["cm"].mean()
    table = city_band_table(*select(tables, POST))
    actual = table.set_index(["city", "hour_band"])["cm_per_order"]
    assert len(actual) == len(expected) == 24
    for key, value in expected.items():
        assert actual[key] == pytest.approx(value, abs=0.001), key


def test_unit_economics_page_shows_the_table():
    script = """
from src.dashboard import economics
from src.dashboard.metrics import apply_filters, load_tables
economics.render(*(apply_filters(t, {"period": ["post_launch"]}) for t in load_tables()))
"""
    app = AppTest.from_string(script, default_timeout=120).run()
    assert not app.exception
    shown = app.dataframe[-1].value
    assert len(shown) == 24
    assert set(shown["Night or day"]) == {"Night", "Day"}
