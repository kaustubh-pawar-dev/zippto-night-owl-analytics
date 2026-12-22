"""Describe the experiment and check that the assignment and exposure are sound."""
import json
from pathlib import Path

import pandas as pd
from scipy import stats

from src.config import PROJECT_ROOT, Settings, load_settings

OUTPUT_DIR = PROJECT_ROOT / "outputs" / "experiments"
GROUPS = ("control", "free_delivery")
SRM_ALARM = 0.001  # the usual threshold for a sample ratio mismatch alarm


def srm_test(n_control: int, n_treatment: int, expected_treatment_share: float = 0.5) -> dict:
    """Chi-square test of the group sizes against the intended split."""
    total = n_control + n_treatment
    expected = [total * (1 - expected_treatment_share), total * expected_treatment_share]
    result = stats.chisquare([n_control, n_treatment], expected)
    return {
        "control": n_control,
        "free_delivery": n_treatment,
        "treatment_share": round(n_treatment / total, 4),
        "p_value": round(float(result.pvalue), 4),
        "alarm": bool(result.pvalue < SRM_ALARM),
    }


def exposure_checks(orders: pd.DataFrame) -> dict:
    """Did the fee waiver reach exactly the customers it was meant for?"""
    post = orders[orders["period"] == "post_launch"].copy()
    post["fee_waived"] = post["delivery_fee"].astype(float) == 0
    night, day = post[post["is_night"]], post[~post["is_night"]]

    treated, control = night["experiment_group"] == "free_delivery", night["experiment_group"] == "control"
    per_customer = night.groupby("customer_id")["fee_waived"].nunique()
    return {
        "night_orders": len(night),
        "treatment_night_orders_not_waived": int((treated & ~night["fee_waived"]).sum()),
        "control_night_orders_waived": int((control & night["fee_waived"]).sum()),
        "customers_with_mixed_night_fees": int((per_customer > 1).sum()),
        "day_orders_waived": int(day["fee_waived"].sum()),
        "pre_launch_night_orders": int(orders.loc[orders["period"] == "pre_launch", "is_night"].sum()),
    }


def describe_design(customers: pd.DataFrame, orders: pd.DataFrame) -> dict:
    """Unit, dates, population and the checks that go with them."""
    assigned = customers.dropna(subset=["experiment_group"])
    groups = assigned["experiment_group"].value_counts()
    delivered = orders[orders["is_delivered"]]

    def customers_with(mask) -> int:
        return int(delivered.loc[mask, "customer_id"].nunique())

    post = delivered["period"] == "post_launch"
    post_orders = orders[orders["period"] == "post_launch"]
    return {
        "randomisation_unit": "customer",
        "assigned_customers": len(assigned),
        "customer_rows": len(customers),
        "unassigned_customers": int(customers["experiment_group"].isna().sum()),
        "duplicate_assignments": int(customers["customer_id"].duplicated().sum()),
        "unexpected_groups": sorted(set(assigned["experiment_group"]) - set(GROUPS)),
        "assignment_dates": sorted(str(d) for d in assigned["assigned_date"].unique()),
        "latest_signup": str(pd.to_datetime(customers["signup_date"]).max().date()),
        "signed_up_after_assignment": int(
            (pd.to_datetime(customers["signup_date"]) > pd.to_datetime(customers["assigned_date"])).sum()
        ),
        "pre_window": [str(orders.loc[orders["period"] == "pre_launch", "order_date"].min()),
                       str(orders.loc[orders["period"] == "pre_launch", "order_date"].max())],
        "experiment_window": [str(post_orders["order_date"].min()), str(post_orders["order_date"].max())],
        "experiment_weeks": int(post_orders["experiment_week"].nunique()),
        "customers_with_pre_launch_orders": customers_with(~post),
        "customers_with_post_launch_orders": customers_with(post),
        "customers_with_post_launch_night_orders": customers_with(post & delivered["is_night"]),
        "customers_never_ordering": int(len(customers) - delivered["customer_id"].nunique()),
        "sample_ratio": srm_test(int(groups["control"]), int(groups["free_delivery"])),
        "exposure": exposure_checks(orders),
    }


def build_design(settings: Settings, output_dir: Path = OUTPUT_DIR) -> dict:
    """Read the analytical tables, describe the design and save it."""
    customers = pd.read_parquet(settings.processed_dir / "dim_customers.parquet")
    orders = pd.read_parquet(settings.processed_dir / "fact_orders.parquet")
    design = describe_design(customers, orders)

    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "design.json").write_text(
        json.dumps(design, indent=2, default=str), encoding="utf-8"
    )
    return design


if __name__ == "__main__":
    print(json.dumps(build_design(load_settings()), indent=2, default=str))
