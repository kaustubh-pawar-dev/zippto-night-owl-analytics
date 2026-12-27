import sys
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_reports import experiment_detail, to_markdown  # noqa: E402


@pytest.fixture(scope="module")
def tables():
    return [content for kind, content in experiment_detail() if kind == "table"]


@pytest.fixture(scope="module")
def page():
    app = AppTest.from_string("from src.dashboard import experiment\nexperiment.render()",
                              default_timeout=120).run()
    assert not app.exception
    return [frame.value for frame in app.dataframe]


def test_saved_report_holds_the_current_tables():
    report = (ROOT / "reports" / "Zippto_report.md").read_text(encoding="utf-8")
    assert to_markdown(experiment_detail()) in report


def test_intervals_and_p_values_match_the_dashboard(tables, page):
    shown = page[0]
    assert len(tables[0]) - 1 == len(shown)
    for row, (_, live) in zip(tables[0][1:], shown.iterrows()):
        assert row == [live["Metric"], f"{live['Lift %']:.2f}",
                       f"{live['Low %']:.2f} to {live['High %']:.2f}", live["Adjusted p"]]


def test_balance_matches_the_dashboard(tables, page):
    shown = page[1]
    assert len(tables[1]) - 1 == len(shown) == 9
    for row, (_, live) in zip(tables[1][1:], shown.iterrows()):
        assert row == [live["metric"], f"{live['control']:.4f}", f"{live['free_delivery']:.4f}",
                       f"{live['std_difference']:.4f}", live["p_value"], live["p_holm"]]


def test_weekly_effects_match_the_output_file(tables):
    saved = pd.read_csv(ROOT / "outputs" / "experiments" / "weekly_effects.csv")
    saved = saved[saved["metric"] == "Night orders per assigned customer"].set_index("week")
    assert [row[0] for row in tables[2][1:]] == [str(week) for week in range(1, 9)]
    for row in tables[2][1:]:
        live = saved.loc[int(row[0])]
        assert float(row[3]) == pytest.approx(live["abs_diff"], abs=0.00005)
        assert float(row[5]) == pytest.approx(live["rel_lift_pct"], abs=0.005)
