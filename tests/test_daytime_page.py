from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.analytics import daytime_habit as dh
from src.dashboard import daytime

ROOT = Path(__file__).resolve().parents[1]


def open_page(cities=(), groups=()):
    script = f"from src.dashboard import daytime\ndaytime.render({cities!r}, {groups!r})"
    app = AppTest.from_string(script, default_timeout=120).run()
    assert not app.exception and not app.error
    return app


@pytest.mark.parametrize("cities, groups", [((), ()), (("Mumbai",), ()),
                                            ((), ("free_delivery",)),
                                            (("Mumbai", "Gurugram"), ("control",))])
def test_page_matches_the_csv(cities, groups):
    app = open_page(cities, groups)
    table = dh.add_ratios(pd.read_csv(dh.OUTPUT_PATH), cities, groups)
    expected = daytime.comparison(dh.changes(table[table["view"] == dh.ALL]))
    pd.testing.assert_frame_equal(app.dataframe[0].value.reset_index(drop=True), expected)
    after = table[(table["view"] == dh.ALL) & (table["period"] == dh.PERIODS[1])]
    sizes = after.set_index("cohort")["customers"]
    assert [app.metric[i].value for i in (0, 1)] == [f"{sizes[c]:,}" for c in dh.COHORTS]


def test_second_view_and_warning():
    app = open_page()
    assert "not proof" in app.warning[0].value
    app.radio[0].set_value(dh.BASELINE).run()
    assert not app.exception
    assert app.metric[0].value == "7,775" and app.metric[1].value == "28,469"


def test_missing_summary_shows_an_error(monkeypatch, tmp_path):
    monkeypatch.setattr(dh, "OUTPUT_PATH", tmp_path / "none.csv")
    app = AppTest.from_string("from src.dashboard import daytime\ndaytime.render()",
                              default_timeout=120).run()
    assert not app.exception and len(app.error) == 1


def test_app_has_ten_pages_and_still_runs():
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    assert source.count("st.Page(") == 10
    assert 'title="Daytime Habit Analysis"' in source
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120).run()
    assert not app.exception
    assert app.metric[0].value == "173,726"
