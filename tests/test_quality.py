from dataclasses import replace

import pytest

from src.cleaning.detect import build_issue_register, run_order_checks
from src.config import load_settings

REAL = load_settings()
HEADER = (
    "order_id,customer_id,store_id,rider_id,city,created_at,source_system,status,"
    "gmv,discount,delivery_fee,promo_code,promised_minutes,delivered_minutes,is_test\n"
)


def test_checks_find_known_problems(tmp_path):
    good = "O1,C1,S1,R1,Mumbai,2026-10-01 01:00:00,app,DELIVERED,100,0,15,,10,9,False\n"
    variant = good.replace("Mumbai", "mumbai")
    orphan_refund = (
        "O9-R,C1,S1,R1,Mumbai,2026-10-01 07:00:00,app,REFUNDED,-50,0,0,,10,,False\n"
    )
    files = {
        "orders.csv": HEADER + good + good + variant + orphan_refund,
        "customers.csv": "customer_id,city,signup_date\nC1,Mumbai,2026-01-01\n",
        "stores.csv": "store_id,city,night_enabled\nS1,Mumbai,True\n",
        "riders.csv": "rider_id,city\nR1,Mumbai\n",
        "experiment_assignment.csv":
            "customer_id,experiment_group,assigned_at\nC1,control,2026-09-28\n",
    }
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")

    found = run_order_checks(tmp_path).set_index("check_id")["rows_affected"]

    assert found["DQ01"] == 1  # identical copy
    assert found["DQ02"] == 1  # city spelling variant of the same ID
    assert found["DQ03"] == 0  # business values agree
    assert found["DQ04"] == 1
    assert found["DQ08"] == 1


@pytest.mark.skipif(not REAL.raw_zip.exists(), reason="dataset not available")
def test_real_issue_register(tmp_path):
    settings = replace(
        REAL, raw_dir=tmp_path / "raw", quality_output_dir=tmp_path / "out"
    )
    register = build_issue_register(settings).set_index("check_id")["rows_affected"]

    assert len(register) == 30
    assert register["DQ01"] == 1133
    assert register["DQ02"] == 2569
    assert register["DQ03"] == 0
    assert register["DQ07"] == 10128
    assert register["DQ08"] == 0
    assert register["DQ11"] == 917
    assert register["DQ13"] == 0
    assert register["DQ20"] == 171
    assert register["DQ30"] == 0  # every case above is a test order
