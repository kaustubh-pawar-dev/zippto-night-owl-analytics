import pytest
from streamlit.testing.v1 import AppTest

from src.dashboard.decision import fee_gain, scenarios
from src.dashboard.metrics import load_tables
from src.dashboard.questions import ROOT, load_answers


def test_all_twelve_answers_have_sql():
    rows = load_answers()
    assert [row["number"] for row in rows] == list(range(1, 13))
    assert all((ROOT / row["sql"]).is_file() for row in rows)


def test_scenarios_match_the_night_economics():
    cube, night = load_tables()
    totals = scenarios(cube, night)
    assert totals["Keep as it is"] / 29343 == pytest.approx(-21.52, abs=0.005)
    assert totals["Keep as it is"] < totals["Close night service in Gurugram and Hyderabad"] < 0
    assert fee_gain(cube) > 0


@pytest.mark.parametrize("script", [
    "from src.dashboard import questions\nquestions.render()",
    """from src.dashboard import decision
from src.dashboard.metrics import load_tables
decision.render(*load_tables())""",
])
def test_pages_run(script):
    app = AppTest.from_string(script, default_timeout=60).run()
    assert not app.exception
