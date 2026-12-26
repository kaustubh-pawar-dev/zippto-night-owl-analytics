import pytest
from streamlit.testing.v1 import AppTest

from src.dashboard.customers import BUCKETS, frequency_chart, load_band, repeat_summary
from src.dashboard.delivery import on_time
from src.dashboard.metrics import apply_filters, load_tables


@pytest.fixture(scope="module")
def data():
    cube, night = load_tables()
    launch = cube.loc[cube["period"] == "post_launch", "order_date"].min()
    return cube, night, load_band(launch)


def test_night_repeat_matches_q8(data):
    band = apply_filters(data[2], {"period": ["post_launch"]})
    assert repeat_summary(band)["repeat_pct"] == pytest.approx(85.72, abs=0.005)


def test_hourly_on_time_adds_up_to_q5(data):
    cube = apply_filters(data[0], {"period": ["post_launch"]})
    night = on_time(cube[cube["is_night"]], ["order_hour"])
    assert 100 * night["on_time_orders"].sum() / night["timed_orders"].sum() == pytest.approx(
        80.31, abs=0.005)


def test_frequency_chart_keeps_the_text_bucket():
    import pandas as pd
    table = pd.DataFrame({"Night orders per customer": BUCKETS, "Customers": [1, 2, 3, 4, 5]})
    assert frequency_chart(table).layout.xaxis.type == "category"


@pytest.mark.parametrize("script", [
    "from src.dashboard import quality\nquality.render()",
    """from src.dashboard import customers, delivery
from src.dashboard.metrics import load_tables
cube, night = load_tables()
launch = cube.loc[cube['period'] == 'post_launch', 'order_date'].min()
customers.render(customers.load_band(launch))
delivery.render(cube, night)""",
])
def test_pages_run(script):
    app = AppTest.from_string(script, default_timeout=60).run()
    assert not app.exception and not app.error
