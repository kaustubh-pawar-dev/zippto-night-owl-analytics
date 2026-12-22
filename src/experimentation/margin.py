"""Order value and margin effects of free delivery."""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from src.config import Settings, load_settings
from src.experimentation.design import OUTPUT_DIR
from src.experimentation.effects import Z95, customer_outcomes, effect_table

# Per assigned customer (zeros included): money earned or lost per person.
CUSTOMER_METRICS = {
    "Night GMV per assigned customer": ("night_gmv", False),
    "Night fee revenue per assigned customer": ("night_fee", False),
    "Night margin per assigned customer": ("night_cm", False),
    "All GMV per assigned customer": ("all_gmv", False),
    "All margin per assigned customer": ("all_cm", False),
}
# Per order: total over total, so heavy buyers count in proportion to their orders.
RATIO_METRICS = {
    "AOV, night orders": ("night_gmv", "night_orders"),
    "Margin per night order": ("night_cm", "night_orders"),
    "Fee revenue per night order": ("night_fee", "night_orders"),
    "AOV, all orders": ("all_gmv", "all_orders"),
    "Margin per order, all orders": ("all_cm", "all_orders"),
}


def percentile(values: np.ndarray, q: float) -> float:
    """Percentile of the usable draws, or NaN when there are none."""
    usable = values[np.isfinite(values)]
    return float(np.percentile(usable, q)) if len(usable) else np.nan


def ratio_effects(
    frame: pd.DataFrame, metrics: dict[str, tuple[str, str]], seed: int, n: int = 2000
) -> pd.DataFrame:
    """Treatment effect on a ratio of sums, resampling whole customers.

    Orders from one customer are not independent, so customers (not orders)
    are the unit that is resampled.
    """
    columns = sorted({c for pair in metrics.values() for c in pair})
    index = {c: i for i, c in enumerate(columns)}
    groups = [frame.loc[frame["treated"] == flag, columns].to_numpy(float) for flag in (0, 1)]
    rng = np.random.default_rng(seed)

    def ratios(sums_by_group, numerator, denominator):
        values = []
        for sums in sums_by_group:
            den = sums[..., index[denominator]]
            with np.errstate(divide="ignore", invalid="ignore"):
                values.append(np.where(den > 0, sums[..., index[numerator]] / den, np.nan))
        return values

    observed = [g.sum(axis=0) for g in groups]
    draws = np.empty((n, 2, len(columns)))
    for i in range(n):
        for g, data in enumerate(groups):
            draws[i, g] = data[rng.integers(0, len(data), len(data))].sum(axis=0)

    rows = []
    for label, (numerator, denominator) in metrics.items():
        control, treated = ratios(observed, numerator, denominator)
        boot_control, boot_treated = ratios([draws[:, 0], draws[:, 1]], numerator, denominator)
        diff, boot_diff = treated - control, boot_treated - boot_control
        lift = 100 * (boot_treated / boot_control - 1)
        usable = boot_diff[np.isfinite(boot_diff)]
        se = usable.std(ddof=1) if len(usable) > 1 else np.nan
        rows.append({
            "metric": label, "control": control, "treatment": treated,
            "abs_diff": diff,
            "ci_low": percentile(boot_diff, 2.5),
            "ci_high": percentile(boot_diff, 97.5),
            "rel_lift_pct": 100 * diff / control if control else np.nan,
            "lift_ci_low": percentile(lift, 2.5),
            "lift_ci_high": percentile(lift, 97.5),
            # With no sampling variation at all (a fixed fee) any difference is certain.
            "p_value": np.nan if not np.isfinite(diff)
                       else 2 * stats.norm.sf(abs(diff) / se) if se > 0
                       else (0.0 if diff != 0 else np.nan),
        })
    return pd.DataFrame(rows)


def margin_decomposition(frame: pd.DataFrame) -> pd.DataFrame:
    """Why does night margin per customer move? More orders, but each earns less."""
    parts = {}
    for flag, name in ((0, "control"), (1, "free_delivery")):
        group = frame[frame["treated"] == flag]
        orders = group["night_orders"].sum()
        parts[name] = {
            "night_orders_per_customer": orders / len(group),
            "night_margin_per_order": group["night_cm"].sum() / orders,
            "night_margin_per_customer": group["night_cm"].sum() / len(group),
            "night_fee_per_order": group["night_fee"].sum() / orders,
        }
    table = pd.DataFrame(parts)
    control, treated = table["control"], table["free_delivery"]
    table["difference"] = treated - control
    result = table.reset_index(names="measure")
    extra = pd.DataFrame([{
        "measure": "order_lift_needed_to_break_even_pct",
        "control": 100 * (control["night_margin_per_order"] / treated["night_margin_per_order"] - 1),
        "free_delivery": 100 * (treated["night_orders_per_customer"]
                                / control["night_orders_per_customer"] - 1),
        "difference": np.nan,
    }])
    return pd.concat([result, extra], ignore_index=True)


def build_margin(settings: Settings, output_dir: Path = OUTPUT_DIR) -> dict:
    """Estimate value and margin effects and save the three tables."""
    customers = pd.read_parquet(settings.processed_dir / "dim_customers.parquet")
    orders = pd.read_parquet(settings.processed_dir / "fact_order_economics.parquet")
    outcomes = customer_outcomes(customers, orders)

    tables = {
        "margin_customer": effect_table(outcomes, CUSTOMER_METRICS, settings.random_seed),
        "margin_ratio": ratio_effects(outcomes, RATIO_METRICS, settings.random_seed),
        "margin_decomposition": margin_decomposition(outcomes),
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(output_dir / f"{name}.csv", index=False)
    return tables


if __name__ == "__main__":
    pd.set_option("display.width", 250, "display.max_columns", 20)
    for name, table in build_margin(load_settings()).items():
        print(f"\n{name}")
        print(table.round(4).to_string(index=False))
