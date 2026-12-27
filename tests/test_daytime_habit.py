import pandas as pd
import pytest

from src.analytics import daytime_habit as dh
from src.config import load_settings

SETTINGS = load_settings()


def order(order_id, customer, date, hour=12, delivered=True, gmv=100.0, refund=0.0, cm=10.0):
    return {"order_id": order_id, "customer_id": customer, "order_date": date,
            "order_hour": hour, "is_night": hour < 4, "is_delivered": delivered,
            "gmv": gmv, "refund_amount": refund, "contribution_margin": cm}


@pytest.fixture
def people():
    return pd.DataFrame({"customer_id": ["N", "D", "Z"], "city": ["Mumbai"] * 3,
                         "experiment_group": ["control"] * 3,
                         "signup_date": ["2026-01-01"] * 3})


@pytest.fixture
def orders():
    return pd.DataFrame([
        order("1", "N", "2026-08-03", hour=4),           # first day, first day-time hour
        order("2", "N", "2026-09-27", refund=50.0),      # last day before launch
        order("3", "N", "2026-09-28", hour=3),           # night order after launch
        order("4", "N", "2026-11-22"),                   # last day after launch
        order("5", "D", "2026-09-01"),
        order("6", "D", "2026-10-01", gmv=300.0),
        order("7", "D", "2026-10-02", hour=1, delivered=False),  # cancelled night order
        order("8", "D", "2026-11-23", hour=1),           # after the window
    ])


def cell(summary, cohort, period, view=dh.ALL):
    table = dh.add_ratios(summary)
    return table.set_index(["view", "cohort", "period"]).loc[(view, cohort, period)]


def test_windows_are_eight_weeks_around_launch():
    spans = dh.windows()
    assert [str(d.date()) for d in spans[dh.PERIODS[0]]] == ["2026-08-03", "2026-09-27"]
    assert [str(d.date()) for d in spans[dh.PERIODS[1]]] == ["2026-09-28", "2026-11-22"]


def test_cohorts_and_day_totals(orders, people):
    summary = dh.build_summary(orders, people, SETTINGS)
    night_before = cell(summary, dh.COHORTS[0], dh.PERIODS[0])
    assert night_before["customers"] == 1 and night_before["orders"] == 2
    assert night_before["gmv"] == 200
    assert night_before["cm"] == pytest.approx(10 + 10 + 0.22 * 50)
    assert night_before["cm_after_refunds"] == 20
    assert night_before["repeat_rate_pct"] == 100
    assert cell(summary, dh.COHORTS[0], dh.PERIODS[1])["orders"] == 1  # night order excluded
    never = cell(summary, dh.COHORTS[1], dh.PERIODS[1])
    assert never["customers"] == 2  # D's cancelled and late night orders do not count


def test_zero_order_customers_stay_in_the_denominator(orders, people):
    summary = dh.build_summary(orders, people, SETTINGS)
    never = cell(summary, dh.COHORTS[1], dh.PERIODS[1])
    assert never["active_customers"] == 1
    assert never["orders_per_customer"] == 0.5
    assert never["gmv_per_customer"] == 150
    assert never["repeat_rate_pct"] == 0
    baseline = cell(summary, dh.COHORTS[1], dh.PERIODS[1], dh.BASELINE)
    assert baseline["customers"] == 1  # Z had no day order before launch


def test_zero_baseline_gives_no_percentage(orders, people):
    summary = dh.build_summary(orders[orders["order_id"] != "5"], people, SETTINGS)
    table = dh.changes(dh.add_ratios(summary)).set_index(["metric", "cohort"])
    row = table.loc[("orders", dh.COHORTS[1])]
    assert row["before"] == 0 and row["change"] == 1 and pd.isna(row["change_pct"])
    assert pd.isna(table.loc[("gmv_per_order", dh.COHORTS[1]), "change_pct"])


def test_output_has_no_identifiers(orders, people):
    summary = dh.build_summary(orders, people, SETTINGS)
    assert list(summary.columns) == dh.KEYS + dh.TOTALS


@pytest.mark.parametrize("problem", ["missing_column", "null", "duplicate", "unknown", "flag",
                                     "short"])
def test_bad_data_is_rejected(orders, people, problem):
    if problem == "missing_column":
        orders = orders.drop(columns="gmv")
    elif problem == "null":
        orders.loc[0, "gmv"] = None
    elif problem == "duplicate":
        orders = pd.concat([orders, orders.iloc[[0]]])
    elif problem == "unknown":
        orders.loc[0, "customer_id"] = "X"
    elif problem == "flag":
        orders.loc[0, "is_night"] = True
    else:
        orders = orders[orders["order_date"] >= "2026-09-01"]
    with pytest.raises(ValueError):
        dh.build_summary(orders, people, SETTINGS)


@pytest.mark.skipif(not (SETTINGS.processed_dir / "fact_order_economics.parquet").exists(),
                    reason="processed data not available")
def test_real_data_reconciles():
    orders, customers = dh.load_inputs(SETTINGS)
    assert not orders["order_id"].str.endswith("-R").any()  # refunds are not orders
    table = dh.add_ratios(dh.build_summary(orders, customers, SETTINGS))
    totals = table[table["view"] == dh.ALL].groupby("period")[["customers", "orders"]].sum()
    assert totals.loc[dh.PERIODS[0]].tolist() == [42000, 143255]
    assert totals.loc[dh.PERIODS[1]].tolist() == [42000, 144383]
    after = table[(table["view"] == dh.ALL) & (table["period"] == dh.PERIODS[1])]
    assert after.set_index("cohort").loc[dh.COHORTS[0], "customers"] == 8968  # as in Q8
    assert after["cm"].sum() / after["orders"].sum() == pytest.approx(97.17, abs=0.005)  # Q6
