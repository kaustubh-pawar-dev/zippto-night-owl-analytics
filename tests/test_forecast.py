import pandas as pd
import pytest

from src.analytics import night_forecast as nf


def order(key, date, city="Mumbai", hour=0, status="DELIVERED"):
    return {"order_key": key, "city": city, "order_date": date, "order_hour": hour,
            "status": status}


@pytest.fixture
def orders():
    return pd.DataFrame([
        order("a", "2026-09-28"),
        order("b", "2026-09-28", hour=3),
        order("c", "2026-09-30"),
        order("d", "2026-09-29", status="CANCELLED"),
        order("e", "2026-09-29", city="Gurugram"),
    ])


def test_dates_are_continuous_and_zero_days_are_kept(orders):
    series = nf.daily_series(orders, "2026-09-28", "2026-10-01")
    mumbai = series[series["city"] == "Mumbai"]
    assert list(mumbai["date"]) == list(pd.date_range("2026-09-28", "2026-10-01"))
    assert list(mumbai["orders"]) == [2, 0, 1, 0]  # cancelled order not counted
    assert len(series) == 8


@pytest.mark.parametrize("change", [{"order_hour": 4}, {"order_date": "2026-09-27"},
                                    {"order_date": "2026-11-23"}, {"city": None},
                                    {"order_key": "b"}])
def test_bad_rows_are_rejected(orders, change):
    for column, value in change.items():
        orders.loc[0, column] = value
    with pytest.raises(ValueError):
        nf.daily_series(orders)


def test_missing_column_and_empty_input_are_rejected(orders):
    with pytest.raises(ValueError):
        nf.daily_series(orders.drop(columns="status"))
    with pytest.raises(ValueError):
        nf.daily_series(orders.iloc[0:0])


def test_real_data_matches_known_totals():
    series = nf.daily_series(nf.load_night_orders())
    assert len(series) == 56 * 4
    assert series["date"].nunique() == 56
    assert series["orders"].sum() == 29343
    assert series.isna().sum().sum() == 0
