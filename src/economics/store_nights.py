"""Allocate the fixed night store cost and prove that none of it is lost."""
import duckdb
import pandas as pd

from src.cleaning.build_marts import quoted
from src.config import PROJECT_ROOT, Settings, load_settings
from src.economics.model import load_cost_model
from src.economics.orders import OUTPUT_DIR

SQL_PATH = PROJECT_ROOT / "sql" / "marts" / "store_night.sql"


def check_allocation(con) -> dict:
    """Allocated plus zero-order cost must equal the total store cost."""
    total, unallocated, zero_nights, nights = con.execute(
        "SELECT sum(store_cost), "
        "coalesce(sum(store_cost) FILTER (WHERE orders = 0), 0), "
        "count(*) FILTER (WHERE orders = 0), count(*) FROM fact_store_night"
    ).fetchone()
    allocated = con.execute(
        "SELECT coalesce(sum(allocated_store_cost), 0) "
        "FROM fact_night_order_allocation"
    ).fetchone()[0]
    if abs(allocated + unallocated - total) > 0.01:
        raise ValueError("Store cost does not reconcile")

    # Every delivered night order must belong to a store-night on the calendar.
    night_orders, placed = con.execute(
        "SELECT (SELECT count(*) FROM fact_order_economics "
        "WHERE is_night AND is_delivered), "
        "(SELECT count(*) FROM fact_night_order_allocation)"
    ).fetchone()
    if night_orders != placed:
        raise ValueError(f"{night_orders - placed} night orders have no store-night")

    cm = con.execute(
        "SELECT sum(cm_before_store_cost) FROM fact_store_night"
    ).fetchone()[0]
    return {
        "store_nights": nights,
        "zero_order_store_nights": zero_nights,
        "night_orders": night_orders,
        "cm_before_store_cost": round(cm, 2),
        "allocated_store_cost": round(allocated, 2),
        "unallocated_store_cost": round(unallocated, 2),
        "total_store_cost": round(total, 2),
        "fully_loaded_cm": round(cm - total, 2),
    }


def build_store_nights(settings: Settings, output_dir=OUTPUT_DIR) -> dict:
    """Create the store-night and allocation tables and save the reconciliation."""
    model = load_cost_model(settings.raw_dir)
    with duckdb.connect() as con:
        for table in ("fact_order_economics", "dim_stores"):
            path = quoted(settings.processed_dir / f"{table}.parquet")
            con.execute(f"CREATE TABLE {table} AS SELECT * FROM read_parquet({path})")
        con.register(
            "store_params",
            pd.DataFrame({"night_store_cost": [model.night_store_cost]}),
        )
        con.execute(SQL_PATH.read_text(encoding="utf-8"))
        summary = check_allocation(con)

        for table in ("fact_store_night", "fact_night_order_allocation"):
            target = quoted(settings.processed_dir / f"{table}.parquet")
            con.execute(f"COPY {table} TO {target} (FORMAT PARQUET)")

    output_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([summary]).to_csv(
        output_dir / "store_night_reconciliation.csv", index=False
    )
    return summary


if __name__ == "__main__":
    for name, value in build_store_nights(load_settings()).items():
        print(f"{name:<28}{value}")
