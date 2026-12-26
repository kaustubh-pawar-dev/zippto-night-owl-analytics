"""Shared KPI layer for the dashboard. Every page takes its numbers from here."""
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[2] / "dashboard_data"
GOODS_MARGIN = 0.22  # from the cost sheet; a test checks it against the raw file
NIGHT_BAND = "00-04 Night"


def load_tables(data_dir: Path = DATA_DIR) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Delivered orders only: the aggregate cube and the night orders."""
    cube = pd.read_parquet(data_dir / "dash_cube.parquet")
    night = pd.read_parquet(data_dir / "dash_night_orders.parquet")
    cube = cube[cube["status"] == "DELIVERED"].copy()
    night = night[night["status"] == "DELIVERED"].copy()
    for frame in (cube, night):
        frame["order_date"] = pd.to_datetime(frame["order_date"])
    cube["week_start"] = pd.to_datetime(cube["week_start"])
    night["week_start"] = night["order_date"] - pd.to_timedelta(night["order_date"].dt.weekday, unit="D")
    night["hour_band"] = NIGHT_BAND
    # Night orders carry no period column: take it from the cube's first post-launch date.
    launch = cube.loc[cube["period"] == "post_launch", "order_date"].min()
    night["period"] = (night["order_date"] >= launch).map({True: "post_launch", False: "pre_launch"})
    return cube, night


def apply_filters(frame: pd.DataFrame, filters: dict) -> pd.DataFrame:
    """filters maps a column name to the chosen values. An empty list means all."""
    for column, values in filters.items():
        if values:
            frame = frame[frame[column].isin(values)]
    return frame


def summarise(cube: pd.DataFrame, night: pd.DataFrame) -> dict:
    """KPIs for one selection. Ratios are None when there is nothing to divide by."""
    def ratio(a: float, b: float) -> float | None:
        return a / b if b else None

    orders = int(cube["orders"].sum())
    gmv = float(cube["gmv"].sum())
    refunds = float(cube["refund_amount"].sum())
    store_cost = float(night["allocated_store_cost"].sum())
    after_refunds = float(cube["contribution_margin"].sum()) - store_cost
    margin = after_refunds + GOODS_MARGIN * refunds  # cost sheet formula (Q6)
    return {
        "orders": orders,
        "gmv": gmv,
        "net_gmv": gmv - refunds,
        "aov": ratio(gmv, orders),
        "on_time_pct": ratio(100 * cube["on_time_orders"].sum(), cube["timed_orders"].sum()),
        "refund_rate_pct": ratio(100 * refunds, gmv),
        "night_share_pct": ratio(100 * cube.loc[cube["is_night"], "orders"].sum(), orders),
        "store_cost": store_cost,
        "cm": margin,
        "cm_per_order": ratio(margin, orders),
        "cm_after_refunds_per_order": ratio(after_refunds, orders),
    }


def by_group(cube: pd.DataFrame, night: pd.DataFrame, column: str) -> pd.DataFrame:
    """One KPI row per value of a column that both tables share (city, week_start)."""
    rows = [{column: value, **summarise(part, night[night[column] == value])}
            for value, part in cube.groupby(column)]
    return pd.DataFrame(rows)


def night_vs_day(cube: pd.DataFrame, night: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for label, flag in (("Night", True), ("Day", False)):
        part = cube[cube["is_night"] == flag]
        if len(part):
            rows.append({"segment": label, **summarise(part, night if flag else night.iloc[0:0])})
    return pd.DataFrame(rows)
