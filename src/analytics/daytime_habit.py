"""Daytime habit analysis: night customers against never-night customers.

Observational only. Night customers chose to order at night, so differences between
the groups are associations and not proof that night delivery caused them.
Run from the project root:  python -m src.analytics.daytime_habit
"""
import pandas as pd

from src.analytics.questions import STATED_LAUNCH_DATE
from src.config import PROJECT_ROOT, Settings, load_settings
from src.dashboard.metrics import GOODS_MARGIN

OUTPUT_PATH = PROJECT_ROOT / "outputs" / "daytime_habit" / "summary.csv"
WINDOW_DAYS = 56  # eight weeks on each side of the launch
PERIODS = ("Before launch", "After launch")
COHORTS = ("Night customers", "Never-night customers")
ALL, BASELINE = "All customers", "Ordered by day before launch"
VIEWS = (ALL, BASELINE)
KEYS = ["view", "city", "experiment_group", "cohort", "period"]
TOTALS = ["customers", "active_customers", "repeat_customers", "orders", "gmv", "cm",
          "cm_after_refunds"]
# name: (numerator, denominator or None for a plain total)
METRICS = {
    "orders": ("orders", None),
    "orders_per_customer": ("orders", "customers"),
    "gmv": ("gmv", None),
    "gmv_per_customer": ("gmv", "customers"),
    "gmv_per_order": ("gmv", "orders"),
    "cm": ("cm", None),
    "cm_per_customer": ("cm", "customers"),
    "cm_per_order": ("cm", "orders"),
    "cm_after_refunds": ("cm_after_refunds", None),
    "active_rate_pct": ("active_customers", "customers"),
    "repeat_rate_pct": ("repeat_customers", "customers"),
}
ORDER_COLUMNS = ["order_id", "customer_id", "order_date", "order_hour", "is_night",
                 "is_delivered", "gmv", "refund_amount", "contribution_margin"]
CUSTOMER_COLUMNS = ["customer_id", "city", "experiment_group", "signup_date"]


def windows(launch: str = STATED_LAUNCH_DATE) -> dict:
    """First and last date of each period, both inclusive."""
    start, day = pd.Timestamp(launch), pd.Timedelta(1, unit="D")
    length = pd.Timedelta(WINDOW_DAYS, unit="D")
    return {PERIODS[0]: (start - length, start - day), PERIODS[1]: (start, start + length - day)}


def validate(orders: pd.DataFrame, customers: pd.DataFrame, settings: Settings) -> None:
    """Fail loudly on anything that would make the comparison wrong."""
    for frame, columns, name in ((orders, ORDER_COLUMNS, "orders"),
                                 (customers, CUSTOMER_COLUMNS, "customers")):
        missing = [c for c in columns if c not in frame.columns]
        if missing:
            raise ValueError(f"{name} is missing columns: {missing}")
        if frame[columns].isna().any().any():
            raise ValueError(f"{name} has missing values")
    if orders["order_id"].duplicated().any() or customers["customer_id"].duplicated().any():
        raise ValueError("Duplicate order or customer IDs")
    if not orders["customer_id"].isin(customers["customer_id"]).all():
        raise ValueError("Orders with an unknown customer")
    night_hour = orders["order_hour"].between(settings.night_start_hour,
                                              settings.night_end_hour - 1)
    if (orders["is_night"].astype(bool) != night_hour).any():
        raise ValueError("Night flag does not match the order hour")
    dates = pd.to_datetime(orders["order_date"])
    spans = windows()
    if dates.min() > spans[PERIODS[0]][0] or dates.max() < spans[PERIODS[1]][1]:
        raise ValueError("The data does not cover eight full weeks on both sides of launch")


def build_summary(orders: pd.DataFrame, customers: pd.DataFrame,
                  settings: Settings | None = None) -> pd.DataFrame:
    """Additive totals per view, city, experiment group, cohort and period. No IDs."""
    validate(orders, customers, settings or load_settings())
    spans = windows()
    dates = pd.to_datetime(orders["order_date"])
    delivered = orders[orders["is_delivered"].astype(bool)].assign(
        date=dates, period=None)
    for period, (first, last) in spans.items():
        delivered.loc[delivered["date"].between(first, last), "period"] = period
    delivered = delivered.dropna(subset=["period"])
    night = delivered["is_night"].astype(bool)

    # Eligible: signed up by the first day of the earlier window.
    people = customers[pd.to_datetime(customers["signup_date"]) <= spans[PERIODS[0]][0]]
    night_ids = delivered.loc[night & (delivered["period"] == PERIODS[1]), "customer_id"]
    people = people.assign(cohort=people["customer_id"].isin(night_ids)
                           .map({True: COHORTS[0], False: COHORTS[1]}))

    day = delivered[~night].astype({"gmv": float, "refund_amount": float,
                                    "contribution_margin": float})
    # Cost sheet formula, as on the dashboard. Day orders carry no store cost.
    day = day.assign(cm=day["contribution_margin"] + GOODS_MARGIN * day["refund_amount"])
    per_customer = day.groupby(["customer_id", "period"], as_index=False).agg(
        orders=("order_id", "size"), gmv=("gmv", "sum"), cm=("cm", "sum"),
        cm_after_refunds=("contribution_margin", "sum"))

    # Every eligible customer appears in both periods, with zeros if they did not order.
    frame = people.merge(pd.DataFrame({"period": PERIODS}), how="cross")
    frame = frame.merge(per_customer, on=["customer_id", "period"], how="left")
    values = ["orders", "gmv", "cm", "cm_after_refunds"]
    frame[values] = frame[values].fillna(0)
    frame = frame.assign(customers=1, active_customers=(frame["orders"] >= 1).astype(int),
                         repeat_customers=(frame["orders"] >= 2).astype(int))
    baseline_ids = day.loc[day["period"] == PERIODS[0], "customer_id"]
    both = pd.concat([frame.assign(view=ALL),
                      frame[frame["customer_id"].isin(baseline_ids)].assign(view=BASELINE)])
    totals = both.groupby(KEYS)[TOTALS].sum()
    grid = pd.MultiIndex.from_product(
        [VIEWS, sorted(people["city"].unique()), sorted(people["experiment_group"].unique()),
         COHORTS, PERIODS], names=KEYS)
    totals = totals.reindex(grid, fill_value=0).reset_index()
    totals["orders"] = totals["orders"].astype(int)
    return totals.round({"gmv": 2, "cm": 2, "cm_after_refunds": 2})


def add_ratios(summary: pd.DataFrame, cities: tuple = (), groups: tuple = ()) -> pd.DataFrame:
    """Sum the chosen cities and groups (empty means all), then divide."""
    chosen = summary
    if cities:
        chosen = chosen[chosen["city"].isin(cities)]
    if groups:
        chosen = chosen[chosen["experiment_group"].isin(groups)]
    table = chosen.groupby(["view", "cohort", "period"])[TOTALS].sum()
    for name, (top, bottom) in METRICS.items():
        if bottom is None:
            continue
        scale = 100 if name.endswith("_pct") else 1
        table[name] = scale * table[top] / table[bottom].where(table[bottom] != 0)
    return table.reset_index()


def changes(table: pd.DataFrame, view: str = ALL) -> pd.DataFrame:
    """Before, after and change for each metric and cohort. No % when 'before' is zero."""
    indexed = table[table["view"] == view].set_index(["cohort", "period"])
    rows = []
    for metric in METRICS:
        for cohort in COHORTS:
            if (cohort, PERIODS[0]) not in indexed.index:
                continue
            before, after = (indexed.loc[(cohort, p), metric] for p in PERIODS)
            change = after - before
            percent = None if pd.isna(before) or before == 0 else 100 * change / abs(before)
            rows.append({"metric": metric, "cohort": cohort, "before": before, "after": after,
                         "change": change, "change_pct": percent})
    return pd.DataFrame(rows)


def load_inputs(settings: Settings) -> tuple[pd.DataFrame, pd.DataFrame]:
    folder = settings.processed_dir
    return (pd.read_parquet(folder / "fact_order_economics.parquet", columns=ORDER_COLUMNS),
            pd.read_parquet(folder / "dim_customers.parquet", columns=CUSTOMER_COLUMNS))


def main() -> None:
    settings = load_settings()
    summary = build_summary(*load_inputs(settings), settings)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    summary.to_csv(OUTPUT_PATH, index=False)
    print(f"Wrote {len(summary)} rows to {OUTPUT_PATH.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
