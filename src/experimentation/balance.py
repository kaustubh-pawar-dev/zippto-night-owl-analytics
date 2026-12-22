"""Check that the two groups looked alike BEFORE the experiment started."""
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.multitest import multipletests

from src.config import Settings, load_settings
from src.experimentation.design import OUTPUT_DIR

SMD_CONCERN = 0.1  # a common threshold for a meaningful baseline difference
CONTINUOUS = {
    "pre_orders": "Delivered orders per customer, 8 pre-launch weeks",
    "pre_gmv": "GMV per customer, pre-launch (INR)",
    "pre_cm": "Contribution margin per customer, pre-launch (INR)",
    "tenure_days": "Days from signup to assignment",
}
BINARY = {"has_pre_order": "Placed at least one pre-launch order"}


def customer_baseline(customers: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    """One row per assigned customer, zeros included, using pre-launch orders only."""
    pre = orders[(orders["period"] == "pre_launch") & orders["is_delivered"]]
    totals = pre.groupby("customer_id").agg(
        pre_orders=("order_id", "count"),
        pre_gmv=("gmv", lambda s: s.astype(float).sum()),
        pre_cm=("contribution_margin", "sum"),
    )
    frame = customers.set_index("customer_id").join(totals)
    frame[["pre_orders", "pre_gmv", "pre_cm"]] = frame[
        ["pre_orders", "pre_gmv", "pre_cm"]
    ].fillna(0)
    frame["has_pre_order"] = (frame["pre_orders"] > 0).astype(float)
    frame["tenure_days"] = (
        pd.to_datetime(frame["assigned_date"]) - pd.to_datetime(frame["signup_date"])
    ).dt.days
    frame["treated"] = (frame["experiment_group"] == "free_delivery").astype(int)
    return frame.reset_index()


def standardised_difference(control: pd.Series, treated: pd.Series) -> float:
    """Difference in means divided by the pooled standard deviation."""
    pooled = np.sqrt((control.var(ddof=1) + treated.var(ddof=1)) / 2)
    return float((treated.mean() - control.mean()) / pooled) if pooled > 0 else 0.0


def compare(frame: pd.DataFrame, column: str, label: str, binary: bool) -> dict:
    control = frame.loc[frame["treated"] == 0, column]
    treated = frame.loc[frame["treated"] == 1, column]
    if binary:
        counts = [int(treated.sum()), int(control.sum())]
        sizes = [len(treated), len(control)]
        table = [[counts[0], sizes[0] - counts[0]], [counts[1], sizes[1] - counts[1]]]
        p_value = stats.chi2_contingency(table, correction=False)[1]
    else:
        p_value = stats.ttest_ind(treated, control, equal_var=False).pvalue
    smd = standardised_difference(control, treated)
    return {
        "metric": label,
        "control": round(float(control.mean()), 4),
        "free_delivery": round(float(treated.mean()), 4),
        "std_difference": round(smd, 4),
        "p_value": round(float(p_value), 4),
        "flag": abs(smd) >= SMD_CONCERN,
    }


def omnibus_test(frame: pd.DataFrame) -> dict:
    """Can the baseline columns together predict who got free delivery?"""
    columns = ["pre_orders", "pre_gmv", "pre_cm", "tenure_days", "has_pre_order"]
    cities = pd.get_dummies(frame["city"], drop_first=True, dtype=float)
    design = sm.add_constant(pd.concat([frame[columns], cities], axis=1))
    full = sm.Logit(frame["treated"], design).fit(disp=0)
    null = sm.Logit(frame["treated"], np.ones((len(frame), 1))).fit(disp=0)
    statistic = 2 * (full.llf - null.llf)
    degrees = design.shape[1] - 1
    return {
        "statistic": round(float(statistic), 3),
        "degrees_of_freedom": degrees,
        "p_value": round(float(stats.chi2.sf(statistic, degrees)), 4),
    }


def balance_table(frame: pd.DataFrame) -> pd.DataFrame:
    """All baseline comparisons, including each city's share of the group."""
    rows = [compare(frame, c, label, False) for c, label in CONTINUOUS.items()]
    rows += [compare(frame, c, label, True) for c, label in BINARY.items()]
    for city in sorted(frame["city"].unique()):
        indicator = frame.assign(in_city=(frame["city"] == city).astype(float))
        rows.append(compare(indicator, "in_city", f"Share in {city}", True))
    return pd.DataFrame(rows)


def permutation_check(frame: pd.DataFrame, seed: int, n: int = 500) -> float:
    """How often would random labels give a smallest p-value this small or smaller?

    This accounts for looking at many baseline metrics at once.
    """
    observed = balance_table(frame)["p_value"].min()
    rng = np.random.default_rng(seed)
    hits = 0
    for _ in range(n):
        shuffled = frame.assign(treated=rng.permutation(frame["treated"].to_numpy()))
        hits += balance_table(shuffled)["p_value"].min() <= observed
    return float((hits + 1) / (n + 1))


def build_balance(settings: Settings, output_dir: Path = OUTPUT_DIR) -> dict:
    """Compute baseline balance and save it."""
    customers = pd.read_parquet(settings.processed_dir / "dim_customers.parquet")
    orders = pd.read_parquet(settings.processed_dir / "fact_order_economics.parquet")
    frame = customer_baseline(customers, orders)

    table = balance_table(frame)
    table["p_holm"] = multipletests(table["p_value"], method="holm")[1].round(4)
    omnibus = omnibus_test(frame)
    omnibus["permutation_min_p"] = round(permutation_check(frame, settings.random_seed), 4)
    output_dir.mkdir(parents=True, exist_ok=True)
    table.to_csv(output_dir / "balance.csv", index=False)
    pd.DataFrame([omnibus]).to_csv(output_dir / "balance_omnibus.csv", index=False)
    return {"table": table, "omnibus": omnibus}


if __name__ == "__main__":
    result = build_balance(load_settings())
    print(result["table"].to_string(index=False))
    print("\nOmnibus test:", result["omnibus"])
