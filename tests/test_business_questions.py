from datetime import date

import duckdb
import pandas as pd
import pytest

from src.analytics.questions import headline, run_all, run_question
from src.analytics.questions_check import check_answers
from src.analytics.register import write_register
from src.config import load_settings

REAL = load_settings()


@pytest.fixture
def tiny():
    """Three users, one never orders; one night customer repeats."""
    d = date(2026, 10, 1)
    orders = pd.DataFrame({
        "order_id": ["A", "B", "C", "D"],
        "customer_id": ["U1", "U1", "U2", "U1"],
        "city": ["Mumbai"] * 4,
        "order_date": [d, d, d, date(2026, 9, 1)],
        "is_night": [True, True, True, True],
        "is_delivered": [True, True, True, True],
        "gmv": [100.0, 100.0, 100.0, 100.0],
        "refund_amount": [0.0, 20.0, 0.0, 0.0],
        "promised_minutes": [10.0, 10.0, 10.0, 10.0],
        "delivered_minutes": [9.0, 10.0, 11.0, 5.0],
        "experiment_group": ["free_delivery", "free_delivery", "control", "free_delivery"],
    })
    users = pd.DataFrame({
        "customer_id": ["U1", "U2", "U3"],
        "experiment_group": ["free_delivery", "control", "control"],
    })
    con = duckdb.connect()
    con.register("fact_orders", orders)
    con.register("dim_customers", users)
    con.register("params", pd.DataFrame({"launch_date": [date(2026, 9, 28)]}))
    yield con
    con.close()


def test_on_time_uses_equal_to_and_ignores_pre_launch(tiny):
    result = run_question(tiny, 5).iloc[0]
    assert (result["measured_orders"], result["on_time_orders"]) == (3, 2)


def test_repeat_rate_counts_customers_not_orders(tiny):
    result = run_question(tiny, 8).iloc[0]
    assert (result["night_customers"], result["repeat_customers"]) == (2, 1)
    assert result["night_repeat_pct"] == 50.0


def test_experiment_rate_includes_users_who_never_ordered(tiny):
    result = run_question(tiny, 12).set_index("experiment_group")
    # Control has 2 assigned users but only one night order: 0.5, not 1.0.
    assert result.loc["control", "night_orders_per_user"] == 0.5
    assert result.loc["free_delivery", "night_orders_per_user"] == 2.0
    assert result.loc["free_delivery", "lift_vs_control_pct"] == 300.0


def test_refund_rate_is_refunded_gmv_over_gmv(tiny):
    result = run_question(tiny, 9).iloc[0]
    assert result["refund_rate_pct"] == pytest.approx(100 * 20 / 300, abs=0.01)


@pytest.mark.skipif(not (REAL.processed_dir / "fact_orders.parquet").exists(),
                    reason="pipeline outputs not available")
def test_real_answers_and_independent_check(tmp_path):
    results = run_all(REAL, tmp_path)
    check = check_answers(REAL, results)
    answers = headline(results)

    assert check["match"].all()
    assert answers["Q1 delivered orders"] == 316981
    assert answers["Q7 most negative city"] == "Hyderabad"
    assert answers["Q10 duplicate rows removed"] == 3702
    assert answers["Q11 UTC raw rows"] == 102224
    assert list(answers["Q2 net GMV by city (ranked)"])[0] == "Bengaluru"
    assert answers["Q6 CM per order"]["night"] < 0 < answers["Q6 CM per order"]["day"]

    document = write_register(results, check, tmp_path / "register.md")
    assert document.read_text(encoding="utf-8").count("sql/business_questions/q") == 12
    assert len([n for n in range(1, 13)
                if (tmp_path / f"q{n:02d}.csv").exists()]) == 12
