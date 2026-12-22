import pandas as pd
import pytest

from src.config import load_settings
from src.experimentation.design import build_design, exposure_checks, srm_test

REAL = load_settings()


def test_srm_accepts_a_random_split_and_flags_a_skewed_one():
    assert srm_test(21000, 21000)["alarm"] is False
    assert srm_test(21098, 20902)["alarm"] is False
    assert srm_test(18000, 24000)["alarm"] is True


def orders(rows):
    """rows: (customer, group, night, fee, period)"""
    return pd.DataFrame(rows, columns=[
        "customer_id", "experiment_group", "is_night", "delivery_fee", "period"
    ])


def test_clean_exposure_has_no_violations():
    result = exposure_checks(orders([
        ("A", "free_delivery", True, 0, "post_launch"),
        ("B", "control", True, 25, "post_launch"),
        ("B", "control", False, 15, "post_launch"),
    ]))
    assert result["treatment_night_orders_not_waived"] == 0
    assert result["control_night_orders_waived"] == 0
    assert result["day_orders_waived"] == 0


def test_contamination_is_detected():
    result = exposure_checks(orders([
        ("A", "free_delivery", True, 25, "post_launch"),   # treated but charged
        ("B", "control", True, 0, "post_launch"),          # control but waived
        ("B", "control", True, 25, "post_launch"),         # same customer, mixed fees
        ("C", "control", False, 0, "post_launch"),         # waiver on a day order
    ]))
    assert result["treatment_night_orders_not_waived"] == 1
    assert result["control_night_orders_waived"] == 1
    assert result["customers_with_mixed_night_fees"] == 1
    assert result["day_orders_waived"] == 1


@pytest.mark.skipif(not (REAL.processed_dir / "fact_orders.parquet").exists(),
                    reason="pipeline outputs not available")
def test_real_design(tmp_path):
    design = build_design(REAL, tmp_path)

    assert design["assigned_customers"] == 42000
    assert design["unassigned_customers"] == design["duplicate_assignments"] == 0
    assert design["assignment_dates"] == ["2026-09-28"]
    assert design["sample_ratio"]["alarm"] is False
    assert design["experiment_weeks"] == 8
    exposure = design["exposure"]
    assert exposure["treatment_night_orders_not_waived"] == 0
    assert exposure["control_night_orders_waived"] == 0
    assert exposure["pre_launch_night_orders"] == 0
