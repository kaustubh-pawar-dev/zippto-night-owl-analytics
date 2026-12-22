"""Answer the twelve questions a second way: pandas straight from the raw files."""
import json

import pandas as pd

from src.analytics.questions import OUTPUT_DIR, STATED_LAUNCH_DATE, headline
from src.config import PROJECT_ROOT, Settings

ALIASES = json.loads(
    (PROJECT_ROOT / "config" / "normalisation.json").read_text(encoding="utf-8")
)["city_aliases"]


def independent_answers(raw_dir) -> dict[str, object]:
    """Recompute every headline answer without SQL or the project's tables."""
    raw = pd.read_csv(raw_dir / "orders.csv")
    sheet = json.loads((raw_dir / "cost_sheet.json").read_text(encoding="utf-8-sig"))
    rider = pd.read_csv(raw_dir / "cost_rider_by_hour.csv").set_index("hour")
    stores = pd.read_csv(raw_dir / "stores.csv")
    assigned = pd.read_csv(raw_dir / "experiment_assignment.csv")

    unique = raw.drop_duplicates("order_id")
    real = unique[~unique["is_test"]]
    is_refund = real["order_id"].str.endswith("-R")
    refunds = real[is_refund]
    refunded = -refunds.groupby(refunds["order_id"].str[:-2])["gmv"].sum()

    orders = real[~is_refund].copy()
    orders["city"] = orders["city"].str.strip().str.lower().map(ALIASES)
    legacy = orders["source_system"].eq("legacy_pos").astype("int64")
    orders["ist"] = pd.to_datetime(orders["created_at"].str[:19], format="mixed") \
        + pd.to_timedelta(legacy * 330, unit="min")
    orders["refund"] = orders["order_id"].map(refunded).fillna(0.0)
    orders["night"] = orders["ist"].dt.hour < 4

    delivered = orders[orders["status"] == "DELIVERED"].copy()
    launched = delivered[delivered["ist"] >= pd.Timestamp(STATED_LAUNCH_DATE)].copy()
    hourly = launched["ist"].dt.hour.map(rider["rider_cost_per_order"])
    launched["cm"] = (
        sheet["gross_margin_on_goods"] * (launched["gmv"] - launched["discount"])
        + launched["delivery_fee"] - hourly - sheet["packaging_cost_per_order"]
    )
    launched["cm_refunds"] = launched["cm"] - sheet["gross_margin_on_goods"] * launched["refund"]

    nights = (orders["ist"].dt.normalize().max() - pd.Timestamp(STATED_LAUNCH_DATE)).days + 1
    stores["city"] = stores["city"].str.strip().str.lower().map(ALIASES)
    night_stores = stores[stores["night_enabled"]]
    unit = sheet["night_store_cost_per_store_per_night_inr"] * nights
    store_cost = len(night_stores) * unit
    city_store_cost = night_stores.groupby("city").size() * unit

    night, day = launched[launched["night"]], launched[~launched["night"]]
    net_gmv = (launched["gmv"] - launched["refund"]).groupby(launched["city"]).sum()
    by_city = net_gmv.sort_values(ascending=False).round(2)
    city_cm = (night.groupby("city")["cm"].sum() - city_store_cost) / night.groupby("city").size()
    city_cm = city_cm.sort_values().round(2)

    on_time = lambda f: round(100 * (f["delivered_minutes"] <= f["promised_minutes"]).mean(), 2)
    refund_rate = lambda f: round(100 * f["refund"].sum() / f["gmv"].sum(), 2)
    per_customer = night.groupby("customer_id").size()

    users = assigned.groupby("experiment_group").size()
    night_by_group = night.merge(assigned, on="customer_id").groupby("experiment_group").size()
    rate = (night_by_group / users).round(4)

    return {
        "Q1 delivered orders": len(delivered),
        "Q2 net GMV by city (ranked)": by_city.to_dict(),
        "Q3 night share %": round(100 * launched["night"].mean(), 2),
        "Q4 AOV": {"night": round(night["gmv"].mean(), 2), "day": round(day["gmv"].mean(), 2)},
        "Q5 on-time %": {"night": on_time(night), "day": on_time(day)},
        "Q6 CM per order": {
            "night": round((night["cm"].sum() - store_cost) / len(night), 2),
            "day": round(day["cm"].mean(), 2),
        },
        "Q6 CM per order after refunds": {
            "night": round((night["cm_refunds"].sum() - store_cost) / len(night), 2),
            "day": round(day["cm_refunds"].mean(), 2),
        },
        "Q7 most negative city": city_cm.index[0],
        "Q7 CM per night order": city_cm.to_dict(),
        "Q8 night repeat %": round(100 * (per_customer >= 2).mean(), 2),
        "Q9 refund rate %": {"night": refund_rate(night), "day": refund_rate(day)},
        "Q10 duplicate rows removed": len(raw) - raw["order_id"].nunique(),
        "Q11 UTC raw rows": int(raw["created_at"].str.endswith("Z").sum()),
        "Q12 night orders per user": rate.to_dict(),
        "Q12 lift %": round(100 * (rate["free_delivery"] / rate["control"] - 1), 2),
    }


def same(a, b) -> bool:
    """Compare two answers, allowing a rounding difference of 0.01."""
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, str):
        return a == b
    return abs(float(a) - float(b)) <= 0.01


def check_answers(settings: Settings, results: dict) -> pd.DataFrame:
    """Compare SQL answers with the pandas answers and save the comparison."""
    sql = headline(results)
    other = independent_answers(settings.raw_dir)
    table = pd.DataFrame(
        [(name, str(sql[name]), str(other[name]), same(sql[name], other[name]))
         for name in sql],
        columns=["answer", "sql", "pandas_check", "match"],
    )
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUTPUT_DIR / "answer_check.csv", index=False)
    if not table["match"].all():
        raise ValueError("SQL and pandas answers disagree")
    return table
