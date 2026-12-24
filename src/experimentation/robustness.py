"""Does the experiment conclusion survive other reasonable analysis choices?"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from src.config import Settings, load_settings
from src.economics.model import load_cost_model
from src.experimentation.design import OUTPUT_DIR
from src.experimentation.effects import adjusted_effect, customer_outcomes, estimate
from src.experimentation.margin import ratio_effects

# label: customer-level column
METRICS = {
    "Night orders per assigned customer": "night_orders",
    "All margin per assigned customer": "all_cm",
    "Night margin per assigned customer": "night_cm",
}
MARGIN_METRICS = ("All margin per assigned customer", "Night margin per assigned customer")


def relative_lift(difference: float, control_mean: float) -> float:
    """Percentage change versus control; meaningless when control is zero or negative."""
    return 100 * difference / control_mean if control_mean > 0 else np.nan


def effect_row(frame: pd.DataFrame, scenario: str, metric: str, column: str,
               adjust: bool = False) -> dict:
    """One scenario/metric result: effect, interval and p-value."""
    if adjust:
        fit = adjusted_effect(frame, column)
        base = estimate(frame, column, binary=False)
        return {"scenario": scenario, "metric": metric, "n_control": base["n_control"],
                "n_treatment": base["n_treatment"], "control_mean": base["control_mean"],
                "abs_diff": fit["adj_diff"], "ci_low": fit["adj_ci_low"],
                "ci_high": fit["adj_ci_high"],
                "rel_lift_pct": relative_lift(fit["adj_diff"], base["control_mean"]),
                "p_value": fit["adj_p_value"]}
    result = estimate(frame, column, binary=False)
    result["rel_lift_pct"] = relative_lift(result["abs_diff"], result["control_mean"])
    return {"scenario": scenario, "metric": metric,
            **{k: result[k] for k in ("n_control", "n_treatment", "control_mean", "abs_diff",
                                      "ci_low", "ci_high", "rel_lift_pct", "p_value")}}


def with_margin_change(orders: pd.DataFrame, per_refund_unit: float) -> pd.DataFrame:
    """Re-state margin for a different refund rule: margin + factor x refund."""
    changed = orders.copy()
    changed["contribution_margin"] = (
        changed["contribution_margin"] + per_refund_unit * changed["refund_amount"].astype(float)
    )
    return changed


def cancelled_order_cost(customers, orders, model) -> pd.DataFrame:
    """Rider and packaging cost of cancelled orders, if those costs were incurred."""
    cancelled = orders[(orders["period"] == "post_launch") & ~orders["is_delivered"]].copy()
    cancelled["cost"] = cancelled["order_hour"].map(model.rider_cost_by_hour) + model.packaging_cost
    cancelled["night_cost"] = cancelled["cost"] * cancelled["is_night"]
    return cancelled.groupby("customer_id")[["cost", "night_cost"]].sum()


def winsorise(frame: pd.DataFrame, columns: list[str], upper: float) -> pd.DataFrame:
    """Cap each outcome at a pooled percentile so a few heavy customers cannot dominate."""
    capped = frame.copy()
    for column in columns:
        capped[column] = capped[column].clip(upper=capped[column].quantile(upper))
    return capped


def clustering_check(orders: pd.DataFrame, outcomes: pd.DataFrame, seed: int) -> pd.DataFrame:
    """How much too narrow is an interval that treats every order as independent?"""
    night = orders[(orders["period"] == "post_launch") & orders["is_night"] & orders["is_delivered"]]
    control = night.loc[night["experiment_group"] == "control", "contribution_margin"]
    treated = night.loc[night["experiment_group"] == "free_delivery", "contribution_margin"]
    naive_width = 2 * stats.norm.ppf(0.975) * np.sqrt(
        control.var() / len(control) + treated.var() / len(treated)
    )
    clustered = ratio_effects(
        outcomes, {"m": ("night_cm", "night_orders")}, seed, n=500
    ).iloc[0]
    clustered_width = clustered["ci_high"] - clustered["ci_low"]
    return pd.DataFrame([{
        "metric": "Margin per night order", "orders": len(night),
        "naive_ci_width": naive_width, "customer_clustered_ci_width": clustered_width,
        "clustered_over_naive": clustered_width / naive_width,
    }])


def build_robustness(settings: Settings, output_dir: Path = OUTPUT_DIR) -> pd.DataFrame:
    """Re-estimate the three key effects under each alternative choice."""
    customers = pd.read_parquet(settings.processed_dir / "dim_customers.parquet")
    orders = pd.read_parquet(settings.processed_dir / "fact_order_economics.parquet")
    allocation = pd.read_parquet(settings.processed_dir / "fact_night_order_allocation.parquet")
    # Orders logged by both systems have two raw timestamps. Keep the same record the
    # pipeline keeps (app before legacy_pos), so the result does not depend on row order.
    staged = (
        pd.read_parquet(settings.processed_dir / "stg_orders.parquet",
                        columns=["order_id", "source_system", "created_at_raw"])
        .sort_values(["order_id", "source_system", "created_at_raw"])
        .drop_duplicates("order_id")
    )
    model = load_cost_model(settings.raw_dir)
    base = customer_outcomes(customers, orders)
    rows: list[dict] = []

    def add(scenario: str, frame: pd.DataFrame, metrics=METRICS, adjust=False):
        for metric in metrics:
            rows.append(effect_row(frame, scenario, metric, METRICS[metric], adjust))

    add("Base case", base)
    add("Adjusted for pre-launch behaviour", base, adjust=True)

    # Refund treatment, and whether cancelled orders cost money.
    gm = model.goods_margin
    no_refund_adjustment = customer_outcomes(customers, with_margin_change(orders, gm))
    add("Refunds ignored in margin (cost sheet formula)", no_refund_adjustment, MARGIN_METRICS)
    cash_refund = customer_outcomes(customers, with_margin_change(orders, gm - 1))
    add("Full cash refund deducted", cash_refund, MARGIN_METRICS)
    extra = cancelled_order_cost(customers, orders, model)
    charged = base.set_index("customer_id")
    charged["all_cm"] = charged["all_cm"] - extra["cost"].reindex(charged.index).fillna(0)
    charged["night_cm"] = charged["night_cm"] - extra["night_cost"].reindex(charged.index).fillna(0)
    add("Cancelled orders carry rider and packaging cost", charged.reset_index(), MARGIN_METRICS)

    # Outliers.
    add("Capped at the 99th percentile", winsorise(base, list(METRICS.values()), 0.99))
    add("Capped at the 99.9th percentile", winsorise(base, list(METRICS.values()), 0.999))
    cutoff = base["all_orders"].quantile(0.999)
    add("Heaviest 0.1% of customers removed", base[base["all_orders"] <= cutoff])

    # Observation windows.
    for label, weeks in (("Weeks 1-4", range(1, 5)), ("Weeks 5-8", range(5, 9)),
                         ("Weeks 2-8 (first week dropped)", range(2, 9)),
                         ("Weeks 1-7 (last week dropped)", range(1, 8))):
        keep = (orders["period"] == "pre_launch") | orders["experiment_week"].isin(list(weeks))
        add(label, customer_outcomes(customers, orders[keep]))

    # Missing baseline: customers with no order before launch.
    add("Only customers who ordered before launch", base[base["has_pre_order"] == 1])

    # Timezone: read every raw timestamp as local time, ignoring the UTC marker.
    naive_hour = staged.set_index("order_id")["created_at_raw"].str[11:13].astype(int)
    wrong_clock = orders.assign(is_night=orders["order_id"].map(naive_hour) < 4)
    add("Wrong timezone: raw timestamps read as local",
        customer_outcomes(customers, wrong_clock), ["Night orders per assigned customer"])

    # Store cost allocation: spreading the fixed cost per order.
    loaded = orders.merge(allocation[["order_id", "fully_loaded_cm"]], on="order_id", how="left")
    loaded["contribution_margin"] = loaded["fully_loaded_cm"].fillna(loaded["contribution_margin"])
    add("Night store cost allocated per order", customer_outcomes(customers, loaded),
        ["Night margin per assigned customer"])

    table = pd.DataFrame(rows)
    reference = table[table["scenario"] == "Base case"].set_index("metric")
    table["same_direction"] = np.sign(table["abs_diff"]) == table["metric"].map(np.sign(reference["abs_diff"]))
    table["significant"] = table["p_value"] < 0.05
    table["base_significant"] = table["metric"].map(reference["p_value"] < 0.05)
    output_dir.mkdir(parents=True, exist_ok=True)
    table.to_csv(output_dir / "robustness.csv", index=False)
    clustering_check(orders, base, settings.random_seed).to_csv(
        output_dir / "clustering_check.csv", index=False
    )
    return table


if __name__ == "__main__":
    pd.set_option("display.width", 250, "display.max_columns", 30, "display.max_rows", 100)
    table = build_robustness(load_settings())
    shown = ["scenario", "metric", "abs_diff", "ci_low", "ci_high", "rel_lift_pct", "p_value"]
    print(table[shown].round(4).to_string(index=False))
