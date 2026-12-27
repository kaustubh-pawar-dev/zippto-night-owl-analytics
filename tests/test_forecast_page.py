"""Night Demand Forecast page (Bonus 2)."""
import shutil

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.analytics import forecast_backtest as fb
from src.analytics import forecast_outlook as fo
from src.dashboard import forecast as page

CITIES = ["Bengaluru", "Gurugram", "Hyderabad", "Mumbai"]


def open_page(cities=()):
    script = f"from src.dashboard import forecast\nforecast.render({cities!r})"
    app = AppTest.from_string(script, default_timeout=120).run()
    assert not app.exception
    return app


@pytest.fixture
def files(monkeypatch, tmp_path):
    """A writable copy of the saved forecast files."""
    shutil.copytree(fb.OUTPUT_DIR, tmp_path, dirs_exist_ok=True)
    monkeypatch.setattr(fb, "OUTPUT_DIR", tmp_path)
    return tmp_path


def test_files_load_with_expected_dates_and_horizon():
    tables = page.load()
    history, outlook = tables["daily_night_demand"], tables["forecast"]
    assert history["date"].max() == pd.Timestamp("2026-11-22")
    assert outlook["date"].min() == pd.Timestamp("2026-11-23")
    assert outlook["date"].max() == pd.Timestamp("2026-12-20")
    assert outlook.groupby("city")["date"].nunique().to_dict() == dict.fromkeys(
        CITIES + [fo.TOTAL], 28)


@pytest.mark.parametrize("cities, total, daily", [
    ((), "14,152", "505.4"),
    (tuple(CITIES), "14,152", "505.4"),
    (("Mumbai",), "4,444", "158.7"),
    (("Mumbai", "Gurugram"), "6,920", "247.1")])
def test_city_filter_changes_totals_and_rows(cities, total, daily):
    app = open_page(cities)
    assert not app.error
    assert [m.value for m in app.metric] == [total, daily, "28"]
    chosen = sorted(cities) or CITIES
    expected = chosen + ([fo.TOTAL] if chosen == CITIES else [])
    assert app.dataframe[0].value["City"].tolist() == expected
    assert app.dataframe[2].value["City"].tolist() == chosen


def test_ranges_are_shown_by_city_and_suppressed_for_all_cities():
    app = open_page()
    ranges = app.dataframe[0].value.set_index("City")["Approximate daily range"]
    assert ranges["Bengaluru"] == "148.2 to 184.2"
    assert ranges[fo.TOTAL] == "Not shown"
    text = " ".join(m.value for m in app.markdown)
    assert "64.3% (range not shown)" in text and "74.4% (range shown)" in text


def test_validation_tables_and_labels():
    app = open_page()
    methods = app.dataframe[1].value.set_index("Method")
    assert len(methods) == len(fb.METHODS)
    assert methods.loc["7-day moving average", "City WAPE %"] == pytest.approx(7.36)
    assert methods.loc["Damped trend", "All-city WAPE %"] == pytest.approx(4.25)
    coverage = app.dataframe[3].value.set_index("City")
    assert coverage.columns.tolist() == [f"Trained on {d} days" for d in fb.TRAIN_DAYS]
    assert coverage.loc[fo.TOTAL, "Trained on 28 days"] == pytest.approx(35.7)
    assert "Retrospective" in app.warning[0].value


@pytest.mark.parametrize("cities", [(), ("Mumbai",), ("Mumbai", "Gurugram")])
def test_chart_keeps_one_colour_per_city(cities):
    tables = page.load()
    chosen = sorted(cities) or CITIES
    chart = page.demand_chart(tables["daily_night_demand"], tables["forecast"], chosen)
    lines = [t for t in chart.data if t.name and ", " in t.name]
    assert len(lines) == 2 * len(chosen)
    for trace in lines:
        assert trace.line.color == page.COLOURS[trace.name.split(", ")[0]]
    assert any(t.name == "Approximate range" for t in chart.data) == (len(chosen) == 1)


def test_unknown_city_shows_a_warning_and_no_numbers():
    app = open_page(("Nowhere",))
    assert not app.metric and not app.dataframe
    assert "No forecast exists" in app.warning[-1].value


@pytest.mark.parametrize("name", list(page.FILES))
def test_missing_file_shows_an_error(files, name):
    (files / f"{name}.csv").unlink()
    app = open_page()
    assert len(app.error) == 1 and not app.metric


@pytest.mark.parametrize("content", ["", "date,city,forecast,lower,upper\n",
                                     "date,city\n2026-11-23,Mumbai\n"])
def test_unusable_file_shows_an_error(files, content):
    (files / "forecast.csv").write_text(content, encoding="utf-8")
    app = open_page()
    assert len(app.error) == 1 and not app.metric
