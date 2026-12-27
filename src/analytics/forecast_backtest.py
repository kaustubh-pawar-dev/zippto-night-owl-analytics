"""Night demand forecast (Bonus 2). Step 2: chronological backtest and method choice.

Each window trains on the first 2, 3 or 4 weeks and forecasts the next 28 days.
Run from the project root:  python -m src.analytics.forecast_backtest
"""
import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing, SimpleExpSmoothing

from src.analytics import night_forecast as nf

HORIZON = 28
TRAIN_DAYS = (14, 21, 28)
MIN_GAIN = 0.05  # a more complex method must cut mean WAPE by this share
MIN_WINS = 2     # and have the lower WAPE in this many of the three windows
OUTPUT_DIR = nf.SERIES_PATH.parent


def last_value(train: np.ndarray, horizon: int) -> np.ndarray:
    return np.repeat(train[-1], horizon)


def moving_average_7(train: np.ndarray, horizon: int) -> np.ndarray:
    return np.repeat(train[-7:].mean(), horizon)


def seasonal_naive(train: np.ndarray, horizon: int) -> np.ndarray:
    """Repeat the last week, so each day takes the same weekday's latest value."""
    return np.resize(train[-7:], horizon)


def weekday_mean_4w(train: np.ndarray, horizon: int) -> np.ndarray:
    """Mean of each weekday over the last four weeks, or fewer if not available."""
    weeks = min(len(train) // 7, 4)
    return np.resize(train[-7 * weeks:].reshape(weeks, 7).mean(axis=0), horizon)


def exp_smoothing(train: np.ndarray, horizon: int) -> np.ndarray:
    fit = SimpleExpSmoothing(train, initialization_method="estimated").fit()
    return np.asarray(fit.forecast(horizon))


def damped_trend(train: np.ndarray, horizon: int) -> np.ndarray:
    fit = ExponentialSmoothing(train, trend="add", damped_trend=True,
                               initialization_method="estimated").fit()
    return np.asarray(fit.forecast(horizon))


# Ordered from simplest to most complex. The selection rule depends on this order.
METHODS = {f.__name__: f for f in (last_value, moving_average_7, seasonal_naive,
                                   weekday_mean_4w, exp_smoothing, damped_trend)}


def forecast(method: str, train: pd.Series, horizon: int = HORIZON) -> np.ndarray:
    values = train.to_numpy(dtype=float)
    if len(values) < 7 or np.isnan(values).any():
        raise ValueError("Need at least seven days of history with no missing values")
    return np.clip(METHODS[method](values, horizon), 0, None)


def backtest(series: pd.DataFrame) -> pd.DataFrame:
    """One row per method, window, city and test day."""
    wide = series.pivot(index="date", columns="city", values="orders")
    if wide.isna().any().any() or not wide.index.equals(
            pd.date_range(wide.index.min(), wide.index.max())):
        raise ValueError("The series needs every date for every city")
    if len(wide) < max(TRAIN_DAYS) + HORIZON:
        raise ValueError("Not enough history for the backtest")
    frames = []
    for days in TRAIN_DAYS:
        train, test = wide.iloc[:days], wide.iloc[days:days + HORIZON]
        for method in METHODS:
            for city in wide.columns:
                frames.append(pd.DataFrame({
                    "method": method, "train_days": days, "city": city, "date": test.index,
                    "actual": test[city].to_numpy(),
                    "forecast": forecast(method, train[city])}))
    return pd.concat(frames, ignore_index=True)


def score(actual: pd.Series, predicted: pd.Series) -> dict:
    error = predicted - actual
    total = actual.abs().sum()
    return {"mae": error.abs().mean(), "rmse": float(np.sqrt((error ** 2).mean())),
            "wape_pct": 100 * error.abs().sum() / total if total else np.nan,
            "bias_pct": 100 * error.sum() / total if total else np.nan}


def metrics(predictions: pd.DataFrame) -> pd.DataFrame:
    """Scores per window, for single city-days and for the all-city daily total."""
    totals = predictions.groupby(["method", "train_days", "date"], as_index=False)[
        ["actual", "forecast"]].sum()
    rows = []
    for level, frame in (("city", predictions), ("total", totals)):
        for (method, days), group in frame.groupby(["method", "train_days"], sort=False):
            rows.append({"level": level, "method": method, "train_days": days,
                         **score(group["actual"], group["forecast"])})
    return pd.DataFrame(rows)


def choose(table: pd.DataFrame) -> str:
    """Start with the simplest method; replace it only on a clear, repeated gain."""
    wape = table[table["level"] == "city"].pivot(index="train_days", columns="method",
                                                 values="wape_pct")
    chosen = next(iter(METHODS))
    for method in list(METHODS)[1:]:
        gain = 1 - wape[method].mean() / wape[chosen].mean()
        if gain >= MIN_GAIN and (wape[method] < wape[chosen]).sum() >= MIN_WINS:
            chosen = method
    return chosen


def main() -> None:
    predictions = backtest(nf.daily_series(nf.load_night_orders()))
    table = metrics(predictions)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    predictions.round({"forecast": 4}).to_csv(OUTPUT_DIR / "backtest_predictions.csv",
                                              index=False)
    table.round(4).to_csv(OUTPUT_DIR / "backtest_metrics.csv", index=False)
    mean = table.groupby(["level", "method"], sort=False)[
        ["mae", "rmse", "wape_pct", "bias_pct"]].mean()
    print(mean.round(2).to_string())
    print(table[table["level"] == "city"].pivot(
        index="method", columns="train_days", values="wape_pct").round(2).to_string())
    print(f"Chosen method: {choose(table)}")


if __name__ == "__main__":
    main()
