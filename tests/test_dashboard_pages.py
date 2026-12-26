import pytest
from streamlit.testing.v1 import AppTest

from src.dashboard.economics import breakdown
from src.dashboard.experiment import PRIMARY, read
from src.dashboard.metrics import apply_filters, load_tables, summarise


@pytest.mark.parametrize("is_night", [True, False])
def test_breakdown_adds_up_to_headline_margin(is_night):
    cube, night = (apply_filters(t, {"period": ["post_launch"]}) for t in load_tables())
    part = cube[cube["is_night"] == is_night]
    costs = night if is_night else night.iloc[0:0]
    assert sum(breakdown(part, costs).values()) == pytest.approx(
        summarise(part, costs)["cm_per_order"], abs=0.01)


def test_experiment_headline_matches_q12():
    row = read("experiment_results").set_index("metric").loc[PRIMARY]
    assert row["control"] == pytest.approx(0.650, abs=0.0005)
    assert row["treatment"] == pytest.approx(0.747, abs=0.0005)
    assert row["rel_lift_pct"] == pytest.approx(14.85, abs=0.005)


def test_unit_economics_page_runs():
    script = """
from src.dashboard import economics
from src.dashboard.metrics import load_tables
economics.render(*load_tables())
"""
    app = AppTest.from_string(script, default_timeout=60).run()
    assert not app.exception
    app.selectbox[0].set_value("Mumbai").run()
    assert not app.exception


def test_experiment_page_runs():
    script = "from src.dashboard import experiment\nexperiment.render()"
    app = AppTest.from_string(script, default_timeout=60).run()
    assert not app.exception and not app.error
