from dataclasses import replace

import pandas as pd
import pytest

from src.config import load_settings
from src.ingestion.profile import build_profile, profile_column, profile_table

REAL = load_settings()


def test_numeric_profile_counts_bad_values():
    series = pd.Series(["10", "-5", "abc", None], name="gmv")
    result = profile_column(series)

    assert result["missing"] == 1
    assert result["invalid"] == 1
    assert result["negative"] == 1
    assert (result["min"], result["max"]) == (-5.0, 10.0)


def test_date_profile_separates_formats():
    series = pd.Series(
        ["2026-09-28 01:00:00", "2026-09-27T19:30:00Z"], name="created_at"
    )
    result = profile_column(series)

    assert len(result["formats"]) == 2
    assert result["first_date"] == "2026-09-27"


def test_exact_and_key_duplicates_are_different_counts():
    frame = pd.DataFrame(
        {"rider_id": ["R1", "R1", "R1"], "city": ["Mumbai", "Mumbai", "mumbai"]}
    )
    result = profile_table("riders.csv", frame)

    assert result["exact_duplicate_rows"] == 1
    assert result["duplicate_key_rows"] == 2


@pytest.mark.skipif(not REAL.raw_zip.exists(), reason="dataset not available")
def test_real_orders_profile(tmp_path):
    settings = replace(
        REAL, raw_dir=tmp_path / "raw", quality_output_dir=tmp_path / "out"
    )
    orders = build_profile(settings)["orders.csv"]

    assert orders["exact_duplicate_rows"] == 1133
    assert orders["duplicate_key_rows"] == 3702
    assert orders["columns"]["gmv"]["negative"] == 10128
    assert orders["columns"]["delivered_minutes"]["missing"] == 18921
    assert orders["columns"]["city"]["unique"] == 13
