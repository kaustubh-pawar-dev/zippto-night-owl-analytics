"""Ask the Data: figures match the dashboard, and unclear questions are declined."""
import duckdb
import pytest
from streamlit.testing.v1 import AppTest

from src.analytics import ask_engine as engine
from src.analytics.ask_parser import Unsupported, parse
from src.dashboard.metrics import by_group, load_tables, summarise


@pytest.fixture(scope="module")
def data():
    return engine.load_data()


@pytest.fixture(scope="module")
def since_launch():
    cube, night = load_tables()
    return (cube[cube["period"] == "post_launch"], night[night["period"] == "post_launch"])


def figure(data, question, metric):
    result = engine.ask(question, data)
    assert result.status == "ok", result.answer
    return result.table.iloc[0][engine.LABELS[metric]]


@pytest.mark.parametrize("question,metric,key", [
    ("orders", "orders", "orders"),
    ("GMV", "gmv", "gmv"),
    ("contribution margin", "cm", "cm"),
    ("margin per order", "cm_per_order", "cm_per_order"),
    ("average order value", "aov", "aov"),
    ("on time rate", "on_time_rate", "on_time_pct"),
    ("night order share", "night_share", "night_share_pct"),
    ("refund rate", "refund_rate", "refund_rate_pct"),
])
def test_matches_the_dashboard_kpis(data, since_launch, question, metric, key):
    assert figure(data, question, metric) == pytest.approx(summarise(*since_launch)[key],
                                                           abs=0.006)


def test_margin_by_city_matches_the_dashboard(data, since_launch):
    expected = by_group(*since_launch, "city").set_index("city")["cm"]
    table = engine.ask("contribution margin by city", data).table.set_index("City")
    for city, value in expected.items():
        assert table.loc[city, "Contribution margin (INR)"] == pytest.approx(value, abs=0.006)


@pytest.mark.parametrize("question,metric,published", [
    ("contribution margin per night order", "cm_per_order", -21.52),
    ("contribution margin per day order", "cm_per_order", 97.17),
    ("repeat rate for night orders", "repeat_rate", 85.72),
    ("night order share", "night_share", 16.89),
    ("average order value for night orders", "aov", 475.08),
])
def test_matches_the_published_answers(data, question, metric, published):
    assert figure(data, question, metric) == pytest.approx(published, abs=0.006)


def test_ranking_names_the_right_city(data):
    result = engine.ask("Which city has the most negative margin per night order?", data)
    assert result.answer.startswith("**Hyderabad**")
    assert list(result.table["City"]) == ["Hyderabad", "Gurugram", "Mumbai", "Bengaluru"]


def test_filters_and_dates_are_parsed(data):
    query = parse("GMV in Bangalore from 1 October to 7 October", data.first, data.last)
    assert query.filters == {"city": ["Bengaluru"]}
    assert (query.start.isoformat(), query.end.isoformat()) == ("2026-10-01", "2026-10-07")
    assert parse("orders", data.first, data.last).filters == {"period": ["post_launch"]}


@pytest.mark.parametrize("question", [
    "GMV in Pune", "GMV in \u092a\u0941\u0923\u0947", "GMV in Mumbai \u092a\u0941\u0923\u0947",
    "orders excluding Mumbai", "orders not in Mumbai", "orders !Mumbai", "GMV > 500",
    "what percentage of orders are from Mumbai", "margin %", "order value",
    "money from orders", "how much are orders", "how many cities have orders",
    "orders by day", "orders in a day", "orders in December", "orders on 31 February",
    "orders between 1 and 7 october", "last month GMV", "late orders", "cancelled orders",
    "GMV and margin", "average margin", "top 3 cities by GMV", "", "x" * 301,
    "delete from cube", "gmv'; drop table cube; --", "orders from read_csv('/etc/passwd')",
])
def test_unclear_or_hostile_questions_are_declined(data, question):
    result = engine.ask(question, data)
    assert result.status == "unsupported"
    assert result.table is None and result.sql == ""


@pytest.mark.parametrize("question", [
    "did free delivery work in Mumbai", "forecast next week", "forecast GMV",
    "forecast for day orders",
])
def test_saved_results_are_not_relabelled_as_filtered(data, question):
    assert engine.ask(question, data).status == "unsupported"


def test_saved_results_are_quoted(data):
    assert "4,444" in engine.ask("forecast for Mumbai", data).answer
    assert "+14.85%" in engine.ask("did free delivery work?", data).answer
    assert "3,702" in engine.ask("q10", data).answer


def test_empty_selection_and_partial_week(data):
    assert engine.ask("night orders before launch", data).status == "empty"
    partial = engine.ask("active customers from 1 October to 7 October", data)
    assert "whole weeks" in partial.answer


def test_user_values_are_bound_not_written_into_sql(data):
    result = engine.ask("orders in Mumbai on 2026-10-01", data)
    assert result.sql.startswith("WITH") and "Mumbai" not in result.sql
    assert "2026-10-01" not in result.sql and "Mumbai" in result.params


def test_column_names_outside_the_allow_list_are_refused():
    with pytest.raises(ValueError):
        engine.build_sql(engine.Query("orders", group="customer_key"))
    with pytest.raises(ValueError):
        engine.build_sql(engine.Query("orders", filters={"customer_key": ["a"]}))


def test_connection_cannot_read_files_or_change_settings(data):
    with engine._connect(data) as con:
        with pytest.raises(duckdb.Error):
            con.execute("SELECT * FROM read_csv('README.md')")
        with pytest.raises(duckdb.Error):
            con.execute("SET enable_external_access = true")


@pytest.mark.parametrize("question", ["orders by city", "repeat rate by city"])
def test_results_carry_no_identifiers(data, question):
    columns = " ".join(engine.ask(question, data).table.columns).lower()
    assert "key" not in columns and "_id" not in columns


def test_unsupported_date_raises_cleanly(data):
    with pytest.raises(Unsupported):
        parse("orders in 2025", data.first, data.last)


def page():
    return AppTest.from_string("from src.dashboard import ask\nask.render()",
                               default_timeout=60).run()


def test_page_answers_declines_and_clears():
    app = page()
    app.chat_input[0].set_value("GMV in Mumbai").run()
    assert not app.exception and len(app.chat_message) == 2
    app.chat_input[0].set_value("GMV in Pune").run()
    assert "pune" in app.warning[-1].value and len(app.chat_message) == 4
    app.button[0].click().run()
    assert len(app.chat_message) == 0


def test_page_survives_an_unexpected_error(monkeypatch):
    def broken(*_):
        raise RuntimeError("secret detail")

    app = page()
    monkeypatch.setattr(engine, "ask", broken)
    app.chat_input[0].set_value("orders").run()
    assert not app.exception
    assert "secret" not in app.warning[-1].value


@pytest.mark.parametrize("question, city", [
    ("Which city has the highest loss per night order?", "Hyderabad"),
    ("Which city has the lowest loss per night order?", "Bengaluru"),
    ("Which city is losing money the most at night?", None),
    ("Which city has the most negative margin per night order?", "Hyderabad"),
])
def test_loss_wording_ranks_in_the_right_direction(data, question, city):
    result = engine.ask(question, data)
    assert result.status == "ok"
    column = "Margin per order (INR)" if "per" in question else "Contribution margin (INR)"
    figures = result.table[column]
    if "lowest loss" in question:
        assert figures.iloc[0] == figures.max()
    else:
        assert figures.iloc[0] == figures.min()
    if city:
        assert result.table["City"].iloc[0] == city
