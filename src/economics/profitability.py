"""Profitability breakdowns, break-even points and sensitivity."""
import duckdb
import pandas as pd

from src.cleaning.build_marts import quoted
from src.config import Settings, load_settings
from src.economics.model import load_cost_model
from src.economics.orders import OUTPUT_DIR

# Order-level breakdowns: margin BEFORE and AFTER allocated night store cost.
DIMENSIONS = ["city", "order_hour", "hour_band", "week_start",
              "experiment_group", "period"]

ORDER_SQL = """
SELECT is_night, {dimension}, count(*) AS orders,
       round(avg(gmv), 2) AS aov,
       round(sum(net_revenue), 2) AS net_revenue,
       round(sum(contribution_margin), 2) AS cm_before_store_cost,
       round(sum(contribution_margin - coalesce(a.allocated_store_cost, 0)), 2)
           AS cm_after_store_cost,
       round(avg(contribution_margin), 2) AS cm_per_order
FROM fact_order_economics o
LEFT JOIN fact_night_order_allocation a USING (order_id)
WHERE o.is_delivered
GROUP BY is_night, {dimension}
ORDER BY is_night, {dimension}
"""

# Night results by city or store come from store-nights, so no cost can be missed.
NIGHT_SQL = """
SELECT {dimension}, count(*) AS store_nights, sum(orders) AS orders,
       round(sum(orders) / count(*), 2) AS orders_per_store_night,
       round(sum(cm_before_store_cost) / sum(orders), 2) AS cm_per_order,
       round(avg(store_cost) / (sum(cm_before_store_cost) / sum(orders)), 2)
           AS break_even_orders_per_store_night,
       round(sum(cm_before_store_cost), 2) AS cm_before_store_cost,
       round(sum(store_cost), 2) AS store_cost,
       round(sum(fully_loaded_cm), 2) AS fully_loaded_cm
FROM fact_store_night
GROUP BY {dimension}
ORDER BY fully_loaded_cm
"""


def break_even(orders: pd.DataFrame, nights: pd.DataFrame, margin: float) -> dict:
    """Volume and basket size needed to cover the night store cost."""
    count = len(orders)
    cm = orders["contribution_margin"].sum()
    cost = nights["store_cost"].sum()
    if count == 0 or cm <= 0:
        raise ValueError("Break-even needs a positive margin per night order")
    aov = float(orders["gmv"].astype(float).mean())
    return {
        "orders_per_store_night": count / len(nights),
        "break_even_orders_per_store_night":
            (cost / len(nights)) / (cm / count),
        "current_night_aov": aov,
        # Discount, fee, refunds, rider cost and volume held constant.
        "break_even_aov": aov + (cost - cm) / count / margin,
    }


def sensitivity(orders: pd.DataFrame, nights: pd.DataFrame) -> pd.DataFrame:
    """Fully loaded night CM when order volume and rider cost change."""
    cm = orders["contribution_margin"].sum()
    rider = orders["rider_cost_inr"].sum()
    cost = nights["store_cost"].sum()
    rows = []
    for volume in (-0.2, -0.1, 0.0, 0.1, 0.2, 0.5):
        for rider_change in (-0.2, -0.1, 0.0, 0.1, 0.2):
            value = (cm - rider_change * rider) * (1 + volume) - cost
            rows.append((volume, rider_change, round(value, 2)))
    return pd.DataFrame(
        rows, columns=["volume_change", "rider_cost_change", "fully_loaded_cm"]
    )


def build_profitability(settings: Settings, output_dir=OUTPUT_DIR) -> dict:
    """Write every breakdown to CSV and return the tables."""
    model = load_cost_model(settings.raw_dir)
    tables = {}
    with duckdb.connect() as con:
        for name in ("fact_order_economics", "fact_night_order_allocation",
                     "fact_store_night"):
            path = quoted(settings.processed_dir / f"{name}.parquet")
            con.execute(f"CREATE TABLE {name} AS SELECT * FROM read_parquet({path})")

        for dimension in DIMENSIONS:
            tables[f"by_{dimension}"] = con.execute(
                ORDER_SQL.format(dimension=dimension)
            ).df()
        for dimension in ("city", "store_id", "week_start"):
            tables[f"night_by_{dimension}"] = con.execute(
                NIGHT_SQL.format(dimension=dimension)
            ).df()

        orders = con.execute(
            "SELECT * FROM fact_order_economics WHERE is_night AND is_delivered"
        ).df()
        nights = con.execute("SELECT * FROM fact_store_night").df()

    tables["break_even"] = pd.DataFrame(
        [break_even(orders, nights, model.goods_margin)]
    ).round(2)
    tables["sensitivity"] = sensitivity(orders, nights)

    output_dir.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(output_dir / f"profit_{name}.csv", index=False)
    return tables


if __name__ == "__main__":
    result = build_profitability(load_settings())
    for name in ("night_by_city", "by_order_hour", "break_even"):
        print(f"\n{name}")
        print(result[name].to_string(index=False))
    print("\nweakest five stores")
    print(result["night_by_store_id"].head(5).to_string(index=False))
