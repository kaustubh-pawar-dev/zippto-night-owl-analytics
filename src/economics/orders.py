"""Apply the cost model to every order and save a summary."""
import duckdb
import pandas as pd

from src.cleaning.build_marts import quoted
from src.config import PROJECT_ROOT, Settings, load_settings
from src.economics.model import load_cost_model

SQL_PATH = PROJECT_ROOT / "sql" / "marts" / "order_economics.sql"
OUTPUT_DIR = PROJECT_ROOT / "outputs" / "economics"

SUMMARY_SQL = """
SELECT period, is_night, experiment_group,
       count(*) AS orders,
       round(sum(gmv), 2) AS gmv,
       round(avg(gmv), 2) AS aov,
       round(sum(net_revenue), 2) AS net_revenue,
       round(sum(rider_cost_inr), 2) AS rider_cost,
       round(sum(packaging_cost_inr), 2) AS packaging_cost,
       round(sum(contribution_margin), 2) AS cm_before_store_cost,
       round(avg(contribution_margin), 2) AS cm_per_order,
       round(avg(CAST(is_margin_positive AS INTEGER)), 4) AS margin_positive_share
FROM fact_order_economics
WHERE is_delivered
GROUP BY period, is_night, experiment_group
ORDER BY period DESC, is_night, experiment_group
"""


def build_order_economics(settings: Settings, output_dir=OUTPUT_DIR) -> pd.DataFrame:
    """Create the order-level table, check it and return the summary."""
    model = load_cost_model(settings.raw_dir)
    params = pd.DataFrame([{
        "goods_margin": model.goods_margin,
        "packaging_cost": model.packaging_cost,
        "full_cash_refund": model.refund_treatment == "full_cash_refund",
        "charge_cancelled": model.charge_cancelled,
    }])

    with duckdb.connect() as con:
        for table in ("fact_orders", "dim_rider_cost"):
            path = quoted(settings.processed_dir / f"{table}.parquet")
            con.execute(f"CREATE TABLE {table} AS SELECT * FROM read_parquet({path})")
        con.register("cost_params", params)
        con.execute(SQL_PATH.read_text(encoding="utf-8"))

        source, result, unpriced = con.execute(
            "SELECT (SELECT count(*) FROM fact_orders), count(*), "
            "count(*) FILTER (WHERE rider_cost_inr IS NULL "
            "OR contribution_margin IS NULL) FROM fact_order_economics"
        ).fetchone()
        if source != result or unpriced:
            raise ValueError(
                f"Cost join failed: {source} in, {result} out, {unpriced} unpriced"
            )

        target = quoted(settings.processed_dir / "fact_order_economics.parquet")
        con.execute(
            f"COPY (SELECT * FROM fact_order_economics ORDER BY order_id) "
            f"TO {target} (FORMAT PARQUET)"
        )
        summary = con.execute(SUMMARY_SQL).df()

    output_dir.mkdir(parents=True, exist_ok=True)
    summary.to_csv(output_dir / "order_economics_summary.csv", index=False)
    return summary


if __name__ == "__main__":
    print(build_order_economics(load_settings()).to_string(index=False))
