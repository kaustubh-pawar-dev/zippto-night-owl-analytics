"""Week-by-week treatment effects and a test for a novelty (fading) effect."""
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import statsmodels.formula.api as smf

from src.config import PROJECT_ROOT, Settings, load_settings
from src.experimentation.design import OUTPUT_DIR
from src.experimentation.effects import customer_outcomes, estimate
from src.experimentation.margin import ratio_effects

FIGURE_DIR = PROJECT_ROOT / "outputs" / "figures"
WEEKS = list(range(1, 9))
ALPHA = 0.05
# label: (panel column, is it a yes/no outcome)
WEEKLY_METRICS = {
    "Night orders per assigned customer": ("night_orders", False),
    "Night conversion (>=1 night order)": ("night_converted", True),
    "Night margin per assigned customer": ("night_cm", False),
}
RATIO_WEEKLY = {
    "AOV, night orders": ("night_gmv", "night_orders"),
    "Night order share of all orders": ("night_orders", "all_orders"),
}


def customer_week_panel(customers: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    """One row per assigned customer per experiment week, zeros included."""
    base = customer_outcomes(customers, orders)[["customer_id", "treated", "city"]]
    post = orders[(orders["period"] == "post_launch") & orders["is_delivered"]].copy()
    post["gmv"] = post["gmv"].astype(float)
    post["night"] = post["is_night"].astype(int)
    post["night_gmv"] = post["gmv"] * post["night"]
    post["night_cm"] = post["contribution_margin"] * post["night"]
    weekly = post.groupby(["customer_id", "experiment_week"]).agg(
        all_orders=("order_id", "count"), night_orders=("night", "sum"),
        night_gmv=("night_gmv", "sum"), night_cm=("night_cm", "sum"),
    )
    full = pd.MultiIndex.from_product(
        [base["customer_id"], WEEKS], names=["customer_id", "experiment_week"]
    )
    panel = weekly.reindex(full, fill_value=0).reset_index()
    panel["night_converted"] = (panel["night_orders"] > 0).astype(float)
    return panel.merge(base, on="customer_id")


def weekly_effects(panel: pd.DataFrame, seed: int, n_boot: int = 500) -> pd.DataFrame:
    """Treatment effect in each week, with the same methods as the whole-period results."""
    rows = []
    for week in WEEKS:
        data = panel[panel["experiment_week"] == week]
        for label, (column, binary) in WEEKLY_METRICS.items():
            result = estimate(data, column, binary)
            rows.append({"week": week, "metric": label, **{
                k: result[k] for k in ("control_mean", "treatment_mean", "abs_diff",
                                       "ci_low", "ci_high", "rel_lift_pct", "p_value")}})
        for _, row in ratio_effects(data, RATIO_WEEKLY, seed + week, n_boot).iterrows():
            rows.append({"week": week, "metric": row["metric"],
                         "control_mean": row["control"], "treatment_mean": row["treatment"],
                         **{k: row[k] for k in ("abs_diff", "ci_low", "ci_high",
                                                "rel_lift_pct", "p_value")}})
    return pd.DataFrame(rows)


def trend_test(panel: pd.DataFrame, column: str) -> dict:
    """Does the treatment effect change from week to week?

    Orders from one customer in different weeks are related, so errors are
    clustered by customer.
    """
    data = panel.assign(week_c=panel["experiment_week"] - np.mean(WEEKS),
                        late=(panel["experiment_week"] > 4).astype(int))
    cluster = {"cov_type": "cluster", "cov_kwds": {"groups": data["customer_id"]}}

    trend = smf.ols(f"{column} ~ treated * week_c", data).fit(**cluster)
    halves = smf.ols(f"{column} ~ treated * late", data).fit(**cluster)
    by_week = smf.ols(f"{column} ~ treated * C(experiment_week)", data).fit(**cluster)
    interactions = [name for name in by_week.params.index if name.startswith("treated:")]
    joint = by_week.wald_test(
        " , ".join(f"{name} = 0" for name in interactions), scalar=True
    )
    slope_low, slope_high = trend.conf_int().loc["treated:week_c"]
    average = trend.params["treated"]
    first_low, first_high = halves.conf_int().loc["treated"]
    second = halves.t_test("treated + treated:late = 0")
    second_low, second_high = second.conf_int()[0]
    return {
        "average_effect": average,
        "weekly_change": trend.params["treated:week_c"],
        "weekly_change_ci_low": slope_low,
        "weekly_change_ci_high": slope_high,
        "weekly_change_p": trend.pvalues["treated:week_c"],
        "weekly_change_pct_of_average": 100 * trend.params["treated:week_c"] / average,
        "first_half_effect": halves.params["treated"],
        "first_half_ci_low": first_low,
        "first_half_ci_high": first_high,
        "second_half_effect": float(second.effect[0]),
        "second_half_ci_low": second_low,
        "second_half_ci_high": second_high,
        "second_half_p": float(second.pvalue),
        "second_minus_first_p": halves.pvalues["treated:late"],
        "any_week_difference_p": float(joint.pvalue),
    }


def verdict(test: dict) -> str:
    """Plain-language reading of the trend test."""
    # One pre-defined test (the linear trend) decides, so looking at two tests
    # does not double the chance of a false alarm. The joint test is shown as support.
    changing = test["weekly_change_p"] < ALPHA
    if not changing:
        return "stable: no evidence that the effect changes over the weeks"
    shrinking = test["weekly_change"] * test["average_effect"] < 0
    return ("fading: the effect shrinks toward zero over the weeks" if shrinking
            else "growing: the effect gets larger in size over the weeks")


def weekly_figure(table: pd.DataFrame, metric: str) -> go.Figure:
    """Weekly effect with its confidence interval."""
    data = table[table["metric"] == metric]
    figure = go.Figure()
    figure.add_trace(go.Scatter(
        x=data["week"], y=data["abs_diff"], mode="lines+markers", name="Effect",
        error_y=dict(type="data", symmetric=False,
                     array=data["ci_high"] - data["abs_diff"],
                     arrayminus=data["abs_diff"] - data["ci_low"]),
    ))
    figure.add_hline(y=0, line_dash="dash")
    figure.update_layout(title=f"{metric}: free delivery minus control, by week",
                         xaxis_title="Experiment week", yaxis_title="Difference")
    return figure


def build_novelty(settings: Settings, output_dir: Path = OUTPUT_DIR,
                  figure_dir: Path = FIGURE_DIR, n_boot: int = 500) -> dict:
    """Weekly effects, trend tests and a chart; saves all three."""
    customers = pd.read_parquet(settings.processed_dir / "dim_customers.parquet")
    orders = pd.read_parquet(settings.processed_dir / "fact_order_economics.parquet")
    panel = customer_week_panel(customers, orders)

    weekly = weekly_effects(panel, settings.random_seed, n_boot)
    trends = pd.DataFrame(
        [{"metric": label, **trend_test(panel, column)}
         for label, (column, _) in WEEKLY_METRICS.items()]
    )
    trends["verdict"] = [verdict(row) for row in trends.to_dict("records")]

    output_dir.mkdir(parents=True, exist_ok=True)
    figure_dir.mkdir(parents=True, exist_ok=True)
    weekly.to_csv(output_dir / "weekly_effects.csv", index=False)
    trends.to_csv(output_dir / "novelty_trend.csv", index=False)
    weekly_figure(weekly, "Night orders per assigned customer").write_html(
        figure_dir / "weekly_night_orders_effect.html", include_plotlyjs="cdn"
    )
    return {"weekly": weekly, "trends": trends}


if __name__ == "__main__":
    pd.set_option("display.width", 250, "display.max_columns", 30)
    result = build_novelty(load_settings())
    freq = result["weekly"][result["weekly"]["metric"] == "Night orders per assigned customer"]
    print(freq.round(4).to_string(index=False))
    print(result["trends"].round(4).T.to_string())
