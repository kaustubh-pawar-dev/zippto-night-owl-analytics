"""Night demand forecast (Bonus 2). Step 3: four-week forecast with rough ranges.

A range is the middle 80% of past backtest errors (actual / forecast). It is shown for a
level only if, built from two windows, it covers 70% to 90% of the third window.
Run from the project root:  python -m src.analytics.forecast_outlook
"""
import pandas as pd

from src.analytics import forecast_backtest as fb
from src.analytics import night_forecast as nf

QUANTILES = (0.1, 0.9)
ACCEPTED_COVERAGE = (70.0, 90.0)
TOTAL = "All cities"


def error_ratios(predictions: pd.DataFrame) -> pd.DataFrame:
    """actual / forecast per backtest day, for each city and for the all-city total."""
    totals = predictions.groupby(["method", "train_days", "date"], as_index=False)[
        ["actual", "forecast"]].sum().assign(city=TOTAL)
    both = pd.concat([predictions, totals], ignore_index=True)
    if (both["forecast"] <= 0).any():
        raise ValueError("Ratio ranges need forecasts above zero")
    return both.assign(ratio=both["actual"] / both["forecast"])


def coverage(ratios: pd.DataFrame) -> pd.DataFrame:
    """Build the range without one window, then count how often that window falls inside."""
    rows = []
    for days in sorted(ratios["train_days"].unique()):
        for city, group in ratios.groupby("city"):
            held = group[group["train_days"] == days]["ratio"]
            low, high = group[group["train_days"] != days]["ratio"].quantile(list(QUANTILES))
            rows.append({"city": city, "held_out_train_days": days,
                         "inside": int(held.between(low, high).sum()), "days": len(held)})
    table = pd.DataFrame(rows)
    level = table["city"].where(table["city"] == TOTAL, "Single city")
    summed = table.groupby(level)[["inside", "days"]].sum()
    percent = 100 * summed["inside"] / summed["days"]
    return pd.DataFrame({"level": percent.index, "coverage_pct": percent.to_numpy(),
                         "range_shown": percent.between(*ACCEPTED_COVERAGE).to_numpy()})


def outlook(series: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    """Forecast the 28 days after the last observed day."""
    predictions = fb.backtest(series)
    method = fb.choose(fb.metrics(predictions))
    ratios = error_ratios(predictions[predictions["method"] == method])
    check = coverage(ratios)
    shown = dict(zip(check["level"], check["range_shown"]))
    wide = series.pivot(index="date", columns="city", values="orders")
    dates = pd.date_range(wide.index.max() + pd.Timedelta(1, unit="D"), periods=fb.HORIZON)
    values = pd.DataFrame({city: fb.forecast(method, wide[city]) for city in wide.columns},
                          index=dates)
    values[TOTAL] = values.sum(axis=1)
    frames = []
    for city in values.columns:
        frame = pd.DataFrame({"date": dates, "city": city, "forecast": values[city].to_numpy()})
        if shown[TOTAL if city == TOTAL else "Single city"]:
            low, high = ratios[ratios["city"] == city]["ratio"].quantile(list(QUANTILES))
            frame = frame.assign(lower=frame["forecast"] * low, upper=frame["forecast"] * high)
        else:
            frame = frame.assign(lower=float("nan"), upper=float("nan"))
        frames.append(frame)
    return pd.concat(frames, ignore_index=True), check, method


def main() -> None:
    result, check, method = outlook(nf.daily_series(nf.load_night_orders()))
    result.round(2).to_csv(fb.OUTPUT_DIR / "forecast.csv", index=False)
    check.round(2).to_csv(fb.OUTPUT_DIR / "range_coverage.csv", index=False)
    print(f"Method: {method}")
    print(check.round(1).to_string(index=False))
    print(f"Forecast dates: {result['date'].min():%d %b} to {result['date'].max():%d %b %Y}")
    daily = result.groupby("city")[["forecast", "lower", "upper"]].first()
    print(daily.round(1).to_string())
    total = result.loc[result["city"] == TOTAL, "forecast"].sum()
    print(f"Four-week total: {total:,.0f}")


if __name__ == "__main__":
    main()
