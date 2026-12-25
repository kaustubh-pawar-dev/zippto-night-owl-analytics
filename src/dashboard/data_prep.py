"""Build the small analytical tables that power the public dashboard.

Only what the dashboard needs is kept. Raw files, rider IDs, promo codes and full
timestamps are left out, and customer and order IDs are replaced by one-way keys.
"""
import hashlib
import json
from pathlib import Path

import duckdb
import pandas as pd

from src.cleaning.build_marts import quoted
from src.config import PROJECT_ROOT, Settings, load_settings

CONFIG_PATH = PROJECT_ROOT / "config" / "dashboard.json"
TABLES = ("dash_cube", "dash_store_night", "dash_customer_band", "dash_night_orders")

CUBE_SQL = """
SELECT order_date, week_start, experiment_week, period, city, store_id, order_hour,
       hour_band, is_night, experiment_group, status,
       count(*)                                              AS orders,
       sum(CAST(gmv AS DOUBLE))                              AS gmv,
       sum(CAST(discount AS DOUBLE))                         AS discount,
       sum(CAST(delivery_fee AS DOUBLE))                     AS delivery_fee,
       sum(CAST(refund_amount AS DOUBLE))                    AS refund_amount,
       sum(net_revenue)                                      AS net_revenue,
       sum(rider_cost_inr)                                   AS rider_cost,
       sum(packaging_cost_inr)                               AS packaging_cost,
       sum(contribution_margin)                              AS contribution_margin,
       count(*) FILTER (WHERE delivered_minutes <= promised_minutes) AS on_time_orders,
       count(*) FILTER (WHERE delivered_minutes IS NOT NULL
                        AND promised_minutes IS NOT NULL)    AS timed_orders
FROM orders
GROUP BY ALL
"""


def load_config(path: Path = CONFIG_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def pseudonymise(values: pd.Series, salt: str) -> pd.Series:
    """One-way, repeatable keys. Each distinct ID is hashed once and mapped back."""
    mapping = {
        value: hashlib.sha256(f"{salt}:{value}".encode()).hexdigest()[:12]
        for value in values.unique()
    }
    return values.map(mapping)


def reconcile(con) -> dict:
    """The deployed cube must add up to the verified order-level economics exactly."""
    source = con.execute(
        "SELECT count(*), sum(CAST(gmv AS DOUBLE)), sum(net_revenue), sum(contribution_margin) "
        "FROM orders"
    ).fetchone()
    cube = con.execute(
        "SELECT sum(orders), sum(gmv), sum(net_revenue), sum(contribution_margin) FROM dash_cube"
    ).fetchone()
    for name, a, b in zip(("orders", "gmv", "net_revenue", "contribution_margin"), source, cube):
        a, b = float(a), float(b)  # sums may come back as decimals or floats
        if abs(a - b) > 0.01:
            raise ValueError(f"Cube does not reconcile on {name}: {a} vs {b}")
    night, night_table = con.execute(
        "SELECT (SELECT count(*) FROM orders WHERE is_night), (SELECT count(*) FROM dash_night_orders)"
    ).fetchone()
    if night != night_table:
        raise ValueError(f"Night orders: {night} in source, {night_table} deployed")
    return {"orders": int(source[0]), "gmv": round(float(source[1]), 2),
            "contribution_margin": round(float(source[3]), 2), "night_orders": int(night)}


def build_dashboard_data(settings: Settings, output_dir: Path | None = None) -> dict:
    """Create the four Parquet tables and check them against the source."""
    config = load_config()
    output_dir = Path(output_dir) if output_dir else PROJECT_ROOT / config["output_dir"]
    output_dir.mkdir(parents=True, exist_ok=True)
    salt = config["pseudonym_salt"]

    processed = settings.processed_dir
    with duckdb.connect() as con:
        for name in ("fact_order_economics", "fact_store_night", "fact_night_order_allocation"):
            con.execute(
                f"CREATE TABLE {name} AS SELECT * FROM read_parquet({quoted(processed / f'{name}.parquet')})"
            )
        con.execute("CREATE TABLE orders AS SELECT * FROM fact_order_economics")
        con.execute(f"CREATE TABLE dash_cube AS {CUBE_SQL}")

        con.execute("""
            CREATE TABLE dash_store_night AS
            SELECT store_night_id, store_id, city, night_date, week_start, orders,
                   cm_before_store_cost, store_cost, fully_loaded_cm
            FROM fact_store_night""")

        people = con.execute("""
            SELECT customer_id, city, experiment_group, week_start, hour_band, is_night,
                   count(*) AS orders, sum(CAST(gmv AS DOUBLE)) AS gmv,
                   sum(contribution_margin) AS contribution_margin
            FROM orders WHERE is_delivered GROUP BY ALL""").df()
        people.insert(0, "customer_key", pseudonymise(people.pop("customer_id"), salt))
        con.register("people", people)
        con.execute("CREATE TABLE dash_customer_band AS SELECT * FROM people")

        night = con.execute("""
            SELECT o.order_id, o.customer_id, o.store_night_id, o.store_id, o.city, o.order_date,
                   o.order_hour, o.experiment_group, o.status,
                   CAST(o.gmv AS DOUBLE) AS gmv, CAST(o.discount AS DOUBLE) AS discount,
                   CAST(o.delivery_fee AS DOUBLE) AS delivery_fee,
                   CAST(o.refund_amount AS DOUBLE) AS refund_amount,
                   o.net_revenue, o.rider_cost_inr AS rider_cost,
                   o.packaging_cost_inr AS packaging_cost, o.contribution_margin,
                   coalesce(a.allocated_store_cost, 0) AS allocated_store_cost,
                   o.delivered_minutes, o.promised_minutes
            FROM orders o
            LEFT JOIN fact_night_order_allocation a USING (order_id)
            WHERE o.is_night""").df()
        night.insert(0, "order_key", pseudonymise(night.pop("order_id"), salt))
        night.insert(1, "customer_key", pseudonymise(night.pop("customer_id"), salt))
        con.register("night", night)
        con.execute("CREATE TABLE dash_night_orders AS SELECT * FROM night")

        checks = reconcile(con)
        for table in TABLES:
            target = quoted(output_dir / f"{table}.parquet")
            con.execute(f"COPY (SELECT * FROM {table}) TO {target} (FORMAT PARQUET, COMPRESSION ZSTD)")

    sizes = {t: round((output_dir / f"{t}.parquet").stat().st_size / 1e6, 2) for t in TABLES}
    if sum(sizes.values()) > config["max_total_megabytes"]:
        raise ValueError(f"Deployment data is {sum(sizes.values()):.1f} MB, over the limit")
    summary = {"reconciliation": checks, "megabytes": sizes,
               "rows": {t: int(pd.read_parquet(output_dir / f"{t}.parquet").shape[0]) for t in TABLES}}
    (output_dir / "manifest.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(build_dashboard_data(load_settings()), indent=2))
