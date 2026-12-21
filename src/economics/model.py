"""The single definition of order economics. All cost values come from the data."""
import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.config import PROJECT_ROOT

RULES_PATH = PROJECT_ROOT / "config" / "economics.json"
REFUND_TREATMENTS = ("margin_on_refunded_goods", "full_cash_refund")


@dataclass(frozen=True)
class CostModel:
    goods_margin: float
    packaging_cost: float
    night_store_cost: float
    rider_cost_by_hour: dict[int, float]
    refund_treatment: str
    charge_cancelled: bool


def load_cost_model(raw_dir: Path, rules_path: Path = RULES_PATH) -> CostModel:
    """Read the cost files and the two business rules, and validate them."""
    sheet = json.loads((raw_dir / "cost_sheet.json").read_text(encoding="utf-8-sig"))
    hourly = pd.read_csv(raw_dir / "cost_rider_by_hour.csv")
    rules = json.loads(Path(rules_path).read_text(encoding="utf-8"))

    if sorted(hourly["hour"]) != list(range(24)):
        raise ValueError("Rider costs must cover hours 0 to 23 exactly once")
    if not (hourly["rider_cost_per_order"] > 0).all():
        raise ValueError("Rider costs must be above zero")
    if rules["refund_treatment"] not in REFUND_TREATMENTS:
        raise ValueError(f"Unknown refund treatment: {rules['refund_treatment']}")
    if not 0 < sheet["gross_margin_on_goods"] <= 1:
        raise ValueError("Goods margin must be between 0 and 1")

    return CostModel(
        goods_margin=float(sheet["gross_margin_on_goods"]),
        packaging_cost=float(sheet["packaging_cost_per_order"]),
        night_store_cost=float(sheet["night_store_cost_per_store_per_night_inr"]),
        rider_cost_by_hour={
            int(row.hour): float(row.rider_cost_per_order)
            for row in hourly.itertuples()
        },
        refund_treatment=rules["refund_treatment"],
        charge_cancelled=bool(rules["charge_fulfilment_on_cancelled"]),
    )


def order_economics(
    model: CostModel,
    gmv: float,
    discount: float,
    delivery_fee: float,
    refund_amount: float,
    order_hour: int,
    is_delivered: bool,
) -> dict[str, float]:
    """Economics of one order BEFORE the night store cost is allocated."""
    revenue = refund_cost = 0.0
    if is_delivered:
        goods_value = gmv - discount
        if model.refund_treatment == "margin_on_refunded_goods":
            goods_value -= refund_amount
        else:
            refund_cost = refund_amount
        revenue = model.goods_margin * goods_value + delivery_fee

    rider = packaging = 0.0
    if is_delivered or model.charge_cancelled:
        rider = model.rider_cost_by_hour[order_hour]
        packaging = model.packaging_cost

    net_revenue = revenue - refund_cost
    return {
        "net_revenue": round(net_revenue, 4),
        "rider_cost": rider,
        "packaging_cost": packaging,
        "contribution_margin": round(net_revenue - rider - packaging, 4),
    }
