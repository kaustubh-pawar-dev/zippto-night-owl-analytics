import numpy as np
import pandas as pd
import pytest

from src.analytics import forecast_outlook as fo
from src.analytics import night_forecast as nf


@pytest.fixture(scope="module")
def real():
    series = nf.daily_series(nf.load_night_orders())
    return series, fo.outlook(series)


def test_horizon_is_exactly_four_weeks_after_the_data(real):
    _, (result, _, _) = real
    for _, group in result.groupby("city"):
        assert list(group["date"]) == list(pd.date_range("2026-11-23", "2026-12-20"))
    assert result["city"].nunique() == 5


def test_total_is_the_sum_of_cities_and_ranges_are_ordered(real):
    _, (result, _, _) = real
    wide = result.pivot(index="date", columns="city", values="forecast")
    np.testing.assert_allclose(wide[fo.TOTAL], wide.drop(columns=fo.TOTAL).sum(axis=1))
    ranged = result.dropna(subset=["lower"])
    assert (ranged["lower"] >= 0).all() and (ranged["lower"] <= ranged["upper"]).all()


def test_forecast_is_the_last_seven_day_average(real):
    series, (result, _, method) = real
    assert method == "moving_average_7"
    mumbai = series[series["city"] == "Mumbai"]["orders"].tail(7).mean()
    assert result[result["city"] == "Mumbai"]["forecast"].eq(mumbai).all()


def test_range_is_shown_only_inside_the_accepted_coverage(real):
    _, (result, check, _) = real
    for row in check.itertuples():
        assert row.range_shown == (70 <= row.coverage_pct <= 90)
        chosen = result[(result["city"] == fo.TOTAL) == (row.level == fo.TOTAL)]
        assert chosen["lower"].notna().all() == row.range_shown


def test_zero_forecast_is_rejected_for_ratio_ranges():
    frame = pd.DataFrame({"method": "m", "train_days": 14, "city": "Mumbai",
                          "date": [pd.Timestamp("2026-10-12")], "actual": [1.0],
                          "forecast": [0.0]})
    with pytest.raises(ValueError):
        fo.error_ratios(frame)
