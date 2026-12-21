"""Recompute night economics in pandas from the raw files and compare with SQL."""
import json

import pandas as pd

from src.config import Settings, load_settings
from src.economics.orders import OUTPUT_DIR


def raw_night_economics(
    raw_dir, full_cash_refund: bool = False, charge_cancelled: bool = False
) -> dict[str, float]:
    """A deliberately separate implementation: no SQL and no shared cost model."""
    raw = pd.read_csv(raw_dir / "orders.csv")
    orders = raw.drop_duplicates("order_id")
    orders = orders[~orders["is_test"]]
    is_refund = orders["order_id"].str.endswith("-R")
    refunds = orders[is_refund]
    refunded = -refunds.groupby(refunds["order_id"].str[:-2])["gmv"].sum()
    orders = orders[~is_refund].copy()

    # Legacy times are UTC; app times are already IST.
    time = pd.to_datetime(orders["created_at"].str[:19], format="mixed")
    legacy = orders["source_system"].eq("legacy_pos").astype("int64")
    shift = pd.to_timedelta(legacy * 330, unit="min")
    orders["ist"] = time + shift
    orders["refund"] = orders["order_id"].map(refunded).fillna(0)

    sheet = json.loads((raw_dir / "cost_sheet.json").read_text(encoding="utf-8-sig"))
    rider = pd.read_csv(raw_dir / "cost_rider_by_hour.csv").set_index("hour")
    stores = pd.read_csv(raw_dir / "stores.csv")

    night = orders[orders["ist"].dt.hour < 4]
    delivered = night[night["status"] == "DELIVERED"]
    costed = night if charge_cancelled else delivered

    goods = delivered["gmv"] - delivered["discount"]
    if not full_cash_refund:
        goods = goods - delivered["refund"]
    revenue = (sheet["gross_margin_on_goods"] * goods + delivered["delivery_fee"]).sum()
    if full_cash_refund:
        revenue -= delivered["refund"].sum()

    fulfilment = (
        costed["ist"].dt.hour.map(rider["rider_cost_per_order"]).sum()
        + len(costed) * sheet["packaging_cost_per_order"]
    )
    nights = (orders["ist"].max().normalize() - night["ist"].min().normalize()).days + 1
    store_cost = (
        stores["night_enabled"].sum() * nights
        * sheet["night_store_cost_per_store_per_night_inr"]
    )
    return {
        "night_orders": int(len(delivered)),
        "cm_before_store_cost": round(float(revenue - fulfilment), 2),
        "total_store_cost": round(float(store_cost), 2),
        "fully_loaded_cm": round(float(revenue - fulfilment - store_cost), 2),
    }


def validate(settings: Settings, output_dir=OUTPUT_DIR) -> dict:
    """Check SQL against pandas, then test the two main assumptions."""
    sql = pd.read_csv(output_dir / "store_night_reconciliation.csv").iloc[0]
    base = raw_night_economics(settings.raw_dir)
    check = pd.DataFrame(
        [(name, sql[name], value, abs(sql[name] - value) < 0.01)
         for name, value in base.items()],
        columns=["metric", "sql_pipeline", "pandas_check", "match"],
    )
    check.to_csv(output_dir / "financial_check.csv", index=False)
    if not check["match"].all():
        raise ValueError("SQL and pandas night economics disagree")

    scenarios = pd.DataFrame([
        {"full_cash_refund": cash, "charge_cancelled": charged,
         **raw_night_economics(settings.raw_dir, cash, charged)}
        for cash in (False, True)
        for charged in (False, True)
    ])
    scenarios.to_csv(output_dir / "assumption_sensitivity.csv", index=False)
    return {"check": check, "scenarios": scenarios}


if __name__ == "__main__":
    for table in validate(load_settings()).values():
        print(table.to_string(index=False))
        print()
