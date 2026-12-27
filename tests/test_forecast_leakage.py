import numpy as np
import pandas as pd
import pytest

from src.analytics import forecast_backtest as fb
from src.analytics import night_forecast as nf


def make_series(days=56):
    dates = pd.date_range("2026-09-28", periods=days)
    return pd.DataFrame({"date": dates, "city": "Mumbai",
                         "orders": np.arange(days) % 7 + 100})


def test_every_window_forecasts_the_28_days_after_training():
    series = make_series()
    result = fb.backtest(series)
    for days, group in result.groupby("train_days"):
        assert group["date"].min() == series["date"].iloc[days]
        assert group.groupby("method")["date"].nunique().eq(28).all()


@pytest.mark.parametrize("method", list(fb.METHODS))
def test_no_future_data_leakage(method):
    series = make_series()
    changed = series.copy()
    changed.loc[14:, "orders"] = 9999  # everything after the first training window
    results = [fb.backtest(s) for s in (series, changed)]
    first, second = (r[(r["train_days"] == 14) & (r["method"] == method)] for r in results)
    assert len(first) == fb.HORIZON
    np.testing.assert_allclose(first["forecast"], second["forecast"])


@pytest.mark.parametrize("method", list(fb.METHODS))
def test_forecasts_are_finite_and_not_negative(method):
    for values in ([0] * 14, [50, 40, 30, 20, 10, 0, 0] * 2):
        result = fb.forecast(method, pd.Series(values))
        assert len(result) == 28 and np.isfinite(result).all() and (result >= 0).all()


def test_baselines_give_known_values():
    train = pd.Series(range(1, 15))
    assert fb.forecast("last_value", train)[0] == 14
    assert fb.forecast("moving_average_7", train)[0] == 11
    assert list(fb.forecast("seasonal_naive", train, 8)) == [8, 9, 10, 11, 12, 13, 14, 8]
    assert fb.forecast("weekday_mean_4w", train)[0] == 4.5


def test_missing_values_and_gaps_are_rejected():
    with pytest.raises(ValueError):
        fb.forecast("last_value", pd.Series([1.0] * 13 + [np.nan]))
    with pytest.raises(ValueError):
        fb.backtest(make_series().drop(index=10))
    with pytest.raises(ValueError):
        fb.backtest(make_series(50))


def test_metrics_and_zero_demand():
    result = fb.score(pd.Series([10.0, 0.0]), pd.Series([8.0, 2.0]))
    assert result["mae"] == 2 and result["rmse"] == 2
    assert result["wape_pct"] == 40 and result["bias_pct"] == 0
    assert np.isnan(fb.score(pd.Series([0.0]), pd.Series([1.0]))["wape_pct"])


def table_of(**wapes):
    return pd.DataFrame([{"level": "city", "method": m, "train_days": d, "wape_pct": v}
                         for m in fb.METHODS
                         for d, v in zip(fb.TRAIN_DAYS, wapes.get(m, [20, 20, 20]))])


def test_selection_rule_needs_a_clear_and_repeated_gain():
    assert fb.choose(table_of()) == "last_value"
    assert fb.choose(table_of(damped_trend=[19.5, 19.5, 19.5])) == "last_value"
    assert fb.choose(table_of(damped_trend=[1, 21, 21])) == "last_value"
    assert fb.choose(table_of(seasonal_naive=[10, 10, 10])) == "seasonal_naive"


def test_real_backtest_has_all_rows():
    result = fb.backtest(nf.daily_series(nf.load_night_orders()))
    assert len(result) == len(fb.METHODS) * 3 * 28 * 4
