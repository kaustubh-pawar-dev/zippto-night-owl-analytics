"""The experiment readout: every metric, one table, with multiplicity control."""
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.stats.multitest import multipletests

from src.config import Settings, load_settings
from src.experimentation.conversion import build_conversion
from src.experimentation.design import OUTPUT_DIR
from src.experimentation.margin import build_margin

ALPHA = 0.05
# An analyst's judgement, not a law: smaller relative changes are treated as immaterial.
MATERIAL_LIFT_PCT = 2.0

# Primary metrics answer the decision: do more people order, do they order more,
# do they spend more, and does the business earn more? Everything else is exploratory.
PRIMARY = {
    "Night conversion (>=1 night order)": "Conversion",
    "Night orders per assigned customer": "Frequency",
    "AOV, night orders": "Order value",
    "All margin per assigned customer": "Margin",
}
MONEY_PER_CUSTOMER = {
    "Night GMV per assigned customer", "Night fee revenue per assigned customer",
    "Night margin per assigned customer", "All GMV per assigned customer",
    "All margin per assigned customer",
}


def holm(p_values: pd.Series) -> pd.Series:
    """Holm-adjusted p-values: controls the chance of any false alarm in a family."""
    valid = p_values.notna()
    adjusted = pd.Series(np.nan, index=p_values.index)
    if valid.any():
        adjusted[valid] = multipletests(p_values[valid], method="holm")[1]
    return adjusted


def combine(conversion: pd.DataFrame, margin_customer: pd.DataFrame,
            margin_ratio: pd.DataFrame) -> pd.DataFrame:
    """Put the three result tables on one footing."""
    parts = []
    for table in (conversion, margin_customer):
        parts.append(table.rename(columns={
            "control_mean": "control", "treatment_mean": "treatment"})[
            ["metric", "n_control", "n_treatment", "control", "treatment", "abs_diff",
             "ci_low", "ci_high", "rel_lift_pct", "lift_ci_low", "lift_ci_high", "p_value"]])
    ratio = margin_ratio.copy()
    ratio["n_control"] = conversion["n_control"].iloc[0]
    ratio["n_treatment"] = conversion["n_treatment"].iloc[0]
    parts.append(ratio[parts[0].columns])
    return pd.concat(parts, ignore_index=True)


def readout(table: pd.DataFrame) -> pd.DataFrame:
    """Add family, corrected p-values, significance and business materiality."""
    table = table.copy()
    table["family"] = np.where(table["metric"].isin(PRIMARY), "primary", "exploratory")
    table["p_holm"] = np.nan
    for family in ("primary", "exploratory"):
        rows = table["family"] == family
        table.loc[rows, "p_holm"] = holm(table.loc[rows, "p_value"])

    table["significant"] = table["p_holm"] < ALPHA
    table["material"] = table["rel_lift_pct"].abs() >= MATERIAL_LIFT_PCT
    direction = np.where(table["abs_diff"] > 0, "higher", "lower")
    table["verdict"] = np.where(
        ~table["significant"], "no detectable difference",
        np.where(table["material"], direction + " (material)", direction + " (small)"),
    )
    # Money effects over the whole free-delivery group, over the 8 weeks.
    money = table["metric"].isin(MONEY_PER_CUSTOMER)
    for column, source in (("total_effect_inr", "abs_diff"),
                           ("total_effect_ci_low", "ci_low"),
                           ("total_effect_ci_high", "ci_high")):
        table[column] = np.where(money, table[source] * table["n_treatment"], np.nan)
    order = {"primary": 0, "exploratory": 1}
    return table.sort_values("family", key=lambda s: s.map(order), kind="stable").reset_index(drop=True)


def build_results(settings: Settings, output_dir: Path = OUTPUT_DIR) -> pd.DataFrame:
    """Run every estimate, apply the readout rules and save the final table."""
    conversion = build_conversion(settings, output_dir)
    margins = build_margin(settings, output_dir)
    table = readout(combine(conversion, margins["margin_customer"], margins["margin_ratio"]))
    table.to_csv(output_dir / "experiment_results.csv", index=False)
    return table


if __name__ == "__main__":
    pd.set_option("display.width", 250, "display.max_columns", 30)
    shown = ["metric", "family", "control", "treatment", "rel_lift_pct", "p_value", "p_holm", "verdict"]
    print(build_results(load_settings())[shown].round(4).to_string(index=False))
