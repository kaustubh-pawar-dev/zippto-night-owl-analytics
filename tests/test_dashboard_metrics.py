import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.dashboard.metrics import (DATA_DIR, GOODS_MARGIN, apply_filters, by_group,
                                   load_tables, night_vs_day, summarise)

ROOT = Path(__file__).resolve().parents[1]
COSTS = ROOT / "data" / "raw" / "extracted" / "cost_sheet.json"


@pytest.fixture(scope="module")
def tables():
    return load_tables()


@pytest.fixture(scope="module")
def launched(tables):
    return tuple(apply_filters(t, {"period": ["post_launch"]}) for t in tables)


def test_headline_answers_are_reproduced(tables, launched):
    split = night_vs_day(*launched).set_index("segment")
    assert summarise(*tables)["orders"] == 316981
    assert summarise(*launched)["night_share_pct"] == pytest.approx(16.89, abs=0.005)
    for column, night, day in (("aov", 475.08, 575.30), ("on_time_pct", 80.31, 66.58),
                               ("cm_per_order", -21.52, 97.17),
                               ("cm_after_refunds_per_order", -24.36, 94.88),
                               ("refund_rate_pct", 2.72, 1.81)):
        assert split.loc["Night", column] == pytest.approx(night, abs=0.005), column
        assert split.loc["Day", column] == pytest.approx(day, abs=0.005), column


def test_night_margin_by_city(launched):
    cube, night = launched
    cities = by_group(cube[cube["is_night"]], night, "city").set_index("city")["cm_per_order"]
    assert cities.round(2).to_dict() == {"Bengaluru": -1.77, "Gurugram": -50.65,
                                         "Hyderabad": -52.14, "Mumbai": -9.41}


def test_allocated_store_cost_covers_every_store_night(tables):
    import pandas as pd
    store = pd.read_parquet(DATA_DIR / "dash_store_night.parquet")
    assert tables[1]["allocated_store_cost"].sum() == pytest.approx(store["store_cost"].sum(), abs=0.01)


def test_group_filter_splits_totals_without_loss(launched):
    parts = [summarise(*(apply_filters(t, {"experiment_group": [g]}) for t in launched))
             for g in ("control", "free_delivery")]
    assert sum(p["cm"] for p in parts) == pytest.approx(summarise(*launched)["cm"], abs=0.01)


@pytest.mark.skipif(not COSTS.exists(), reason="raw cost sheet not available")
def test_goods_margin_matches_cost_sheet():
    values = json.loads(COSTS.read_text(encoding="utf-8")).values()
    assert GOODS_MARGIN in values


def test_app_runs_with_default_and_day_only_filters():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not app.exception
    assert app.metric[0].value == "173,726"
    app.multiselect[1].set_value(["17-22 Evening"]).run()
    assert not app.exception
