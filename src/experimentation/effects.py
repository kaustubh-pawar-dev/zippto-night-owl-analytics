"""Customer-level treatment effects with intention-to-treat denominators."""
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

from src.experimentation.balance import customer_baseline

Z95 = 1.959963984540054
COVARIATES = ["pre_orders", "pre_gmv", "has_pre_order", "tenure_days"]


def customer_outcomes(customers: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    """One row per assigned customer, zeros included, from post-launch delivered orders."""
    post = orders[(orders["period"] == "post_launch") & orders["is_delivered"]].copy()
    post["gmv"] = post["gmv"].astype(float)
    post["fee"] = post["delivery_fee"].astype(float)
    night = post[post["is_night"]]

    def per_customer(frame: pd.DataFrame, prefix: str) -> pd.DataFrame:
        grouped = frame.groupby("customer_id")
        return pd.DataFrame({
            f"{prefix}_orders": grouped.size(),
            f"{prefix}_gmv": grouped["gmv"].sum(),
            f"{prefix}_cm": grouped["contribution_margin"].sum(),
            f"{prefix}_fee": grouped["fee"].sum(),
        })

    frame = customer_baseline(customers, orders).set_index("customer_id")
    for prefix, subset in (("night", night), ("day", post[~post["is_night"]]), ("all", post)):
        frame = frame.join(per_customer(subset, prefix))
    numeric = [c for c in frame.columns if c.split("_")[0] in ("night", "day", "all")]
    frame[numeric] = frame[numeric].fillna(0)
    frame["night_converted"] = (frame["night_orders"] > 0).astype(float)
    frame["any_converted"] = (frame["all_orders"] > 0).astype(float)
    frame["night_repeat"] = (frame["night_orders"] >= 2).astype(float)
    return frame.reset_index()


def bootstrap_lift(
    frame: pd.DataFrame, columns: list[str], seed: int, n: int = 2000
) -> pd.DataFrame:
    """95% intervals for the relative lift, resampling whole customers in each group."""
    rng = np.random.default_rng(seed)
    groups = [frame.loc[frame["treated"] == flag, columns].to_numpy(float) for flag in (0, 1)]
    lifts = np.empty((n, len(columns)))
    with np.errstate(divide="ignore", invalid="ignore"):
        for i in range(n):
            control, treated = (
                g[rng.integers(0, len(g), len(g))].mean(axis=0) for g in groups
            )
            lifts[i] = 100 * (treated / control - 1)
    lifts[~np.isfinite(lifts)] = np.nan
    low, high = np.nanpercentile(lifts, [2.5, 97.5], axis=0)
    return pd.DataFrame({"lift_ci_low": low, "lift_ci_high": high}, index=columns)


def adjusted_effect(frame: pd.DataFrame, column: str) -> dict:
    """Difference after adjusting for pre-launch behaviour, with robust errors."""
    cities = pd.get_dummies(frame["city"], drop_first=True, dtype=float)
    design = sm.add_constant(pd.concat([frame[["treated"] + COVARIATES], cities], axis=1))
    fit = sm.OLS(frame[column], design).fit(cov_type="HC1")
    low, high = fit.conf_int().loc["treated"]
    return {"adj_diff": fit.params["treated"], "adj_ci_low": low, "adj_ci_high": high,
            "adj_p_value": fit.pvalues["treated"]}


def estimate(frame: pd.DataFrame, column: str, binary: bool) -> dict:
    """Unadjusted effect of free delivery on one customer-level outcome."""
    control = frame.loc[frame["treated"] == 0, column].to_numpy(float)
    treated = frame.loc[frame["treated"] == 1, column].to_numpy(float)
    diff = treated.mean() - control.mean()

    if binary:
        pooled = (treated.sum() + control.sum()) / (len(treated) + len(control))
        se_test = np.sqrt(pooled * (1 - pooled) * (1 / len(treated) + 1 / len(control)))
        p_value = 2 * stats.norm.sf(abs(diff) / se_test)
        se = np.sqrt(treated.mean() * (1 - treated.mean()) / len(treated)
                     + control.mean() * (1 - control.mean()) / len(control))
    else:
        test = stats.ttest_ind(treated, control, equal_var=False)
        p_value = test.pvalue
        se = np.sqrt(treated.var(ddof=1) / len(treated) + control.var(ddof=1) / len(control))

    return {
        "n_control": len(control), "n_treatment": len(treated),
        "control_mean": control.mean(), "treatment_mean": treated.mean(),
        "abs_diff": diff, "ci_low": diff - Z95 * se, "ci_high": diff + Z95 * se,
        "rel_lift_pct": 100 * diff / control.mean() if control.mean() else np.nan,
        "p_value": p_value,
    }


def effect_table(frame: pd.DataFrame, metrics: dict[str, tuple[str, bool]], seed: int) -> pd.DataFrame:
    """Unadjusted and adjusted effects for several metrics, one row each."""
    columns = [column for column, _ in metrics.values()]
    lifts = bootstrap_lift(frame, columns, seed)
    rows = []
    for label, (column, binary) in metrics.items():
        row = {"metric": label, **estimate(frame, column, binary)}
        row.update(lifts.loc[column].to_dict())
        row.update(adjusted_effect(frame, column))
        rows.append(row)
    return pd.DataFrame(rows)
