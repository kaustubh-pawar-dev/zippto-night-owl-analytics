"""Night demand forecast (Bonus 2). Step 1: daily delivered night orders by city.

Run from the project root:  python -m src.analytics.night_forecast
"""
from pathlib import Path

import pandas as pd

from src.analytics.questions import STATED_LAUNCH_DATE
from src.config import PROJECT_ROOT, load_settings

SOURCE_PATH = PROJECT_ROOT / "dashboard_data" / "dash_night_orders.parquet"
SERIES_PATH = PROJECT_ROOT / "outputs" / "forecast" / "daily_night_demand.csv"
OBSERVED_START = STATED_LAUNCH_DATE
OBSERVED_END = "2026-11-22"  # last day of the eight observed weeks
COLUMNS = ["order_key", "city", "order_date", "order_hour", "status"]


def load_night_orders(path: Path = SOURCE_PATH) -> pd.DataFrame:
    return pd.read_parquet(path, columns=COLUMNS)


def validate(orders: pd.DataFrame, start: str, end: str) -> None:
    """Fail loudly on anything that would distort the daily counts."""
    missing = [c for c in COLUMNS if c not in orders.columns]
    if missing:
        raise ValueError(f"Night orders are missing columns: {missing}")
    if orders.empty:
        raise ValueError("No night orders")
    if orders[COLUMNS].isna().any().any():
        raise ValueError("Night orders have missing values")
    if orders["order_key"].duplicated().any():
        raise ValueError("Duplicate order keys")
    settings = load_settings()
    hours = orders["order_hour"].between(settings.night_start_hour, settings.night_end_hour - 1)
    if not hours.all():
        raise ValueError("Orders outside the night hours")
    dates = pd.to_datetime(orders["order_date"])
    if not dates.between(pd.Timestamp(start), pd.Timestamp(end)).all():
        raise ValueError("Orders outside the observed dates")


def daily_series(orders: pd.DataFrame, start: str = OBSERVED_START,
                 end: str = OBSERVED_END) -> pd.DataFrame:
    """One row per date and city. Days without a delivered order are kept as zero."""
    validate(orders, start, end)
    delivered = orders[orders["status"] == "DELIVERED"]
    delivered = delivered.assign(date=pd.to_datetime(delivered["order_date"]))
    grid = pd.MultiIndex.from_product(
        [pd.date_range(start, end, freq="D"), sorted(orders["city"].unique())],
        names=["date", "city"])
    counts = delivered.groupby(["date", "city"]).size().reindex(grid, fill_value=0)
    return counts.rename("orders").reset_index()


def main() -> None:
    series = daily_series(load_night_orders())
    SERIES_PATH.parent.mkdir(parents=True, exist_ok=True)
    series.to_csv(SERIES_PATH, index=False)
    print(f"Wrote {len(series)} rows, {series['orders'].sum()} delivered night orders")


if __name__ == "__main__":
    main()
