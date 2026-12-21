"""Recompute the headline totals in pandas, without the SQL cleaning logic."""
import pandas as pd

from src.config import Settings


def independent_totals(settings: Settings) -> dict[str, float]:
    """Apply the cleaning rules a second way, straight from the raw CSV."""
    raw = pd.read_csv(settings.raw_dir / "orders.csv")
    unique = raw.drop_duplicates("order_id")
    real = unique[~unique["is_test"]]
    is_refund = real["order_id"].str.endswith("-R")
    orders, refunds = real[~is_refund], real[is_refund]
    return {
        "orders": len(orders),
        "gmv": orders["gmv"].sum(),
        "discount": orders["discount"].sum(),
        "delivery_fee": orders["delivery_fee"].sum(),
        "refund_amount": -refunds["gmv"].sum(),
    }


def pipeline_totals(settings: Settings) -> dict[str, float]:
    """The same totals taken from the pipeline's fact table."""
    fact = pd.read_parquet(settings.processed_dir / "fact_orders.parquet")
    money = ["gmv", "discount", "delivery_fee", "refund_amount"]
    totals = {name: fact[name].astype(float).sum() for name in money}
    return {"orders": len(fact), **totals}


def verify(settings: Settings) -> pd.DataFrame:
    """Compare both methods, save the comparison and stop on any mismatch."""
    expected = independent_totals(settings)
    actual = pipeline_totals(settings)
    table = pd.DataFrame(
        [
            (name, round(actual[name], 2), round(expected[name], 2),
             abs(actual[name] - expected[name]) < 0.01)
            for name in expected
        ],
        columns=["metric", "sql_pipeline", "pandas_check", "match"],
    )
    table.to_csv(settings.quality_output_dir / "independent_check.csv", index=False)
    if not table["match"].all():
        raise ValueError("The pipeline and the independent check disagree")
    return table
