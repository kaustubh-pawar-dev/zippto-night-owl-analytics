from dataclasses import replace
from zipfile import ZipFile

import pytest

from src.config import load_settings
from src.ingestion.inventory import build_inventory, describe_file

REAL = load_settings()


def make_settings(tmp_path, files):
    """Build a tiny ZIP so the tests do not depend on the real dataset."""
    zip_path = tmp_path / "sample.zip"
    with ZipFile(zip_path, "w") as archive:
        for name, text in files.items():
            archive.writestr(name, text)
    return replace(
        REAL,
        raw_zip=zip_path,
        raw_dir=tmp_path / "raw",
        quality_output_dir=tmp_path / "out",
        raw_files=("riders.csv",),
    )


def test_inventory_counts_rows_and_ignores_extra_entries(tmp_path):
    settings = make_settings(tmp_path, {
        "riders.csv": "rider_id,city\nR1,Mumbai\nR2,Mumbai\n",
        "extra.txt": "ignore me",
    })
    records = build_inventory(settings)

    assert records[0]["rows"] == 2
    assert not (settings.raw_dir / "extra.txt").exists()
    assert (settings.quality_output_dir / "source_inventory.json").exists()


def test_missing_source_file_is_an_error(tmp_path):
    settings = make_settings(tmp_path, {"extra.txt": "x"})
    with pytest.raises(FileNotFoundError):
        build_inventory(settings)


def test_unexpected_columns_are_an_error(tmp_path):
    path = tmp_path / "riders.csv"
    path.write_text("rider_id,town\nR1,Mumbai\n", encoding="utf-8")
    with pytest.raises(ValueError):
        describe_file(path)


@pytest.mark.skipif(not REAL.raw_zip.exists(), reason="dataset not available")
def test_real_dataset_shape(tmp_path):
    settings = replace(
        REAL, raw_dir=tmp_path / "raw", quality_output_dir=tmp_path / "out"
    )
    rows = {r["file"]: r["rows"] for r in build_inventory(settings)}

    assert rows == {
        "orders.csv": 340249,
        "customers.csv": 42000,
        "stores.csv": 28,
        "riders.csv": 240,
        "experiment_assignment.csv": 42000,
        "cost_rider_by_hour.csv": 24,
        "cost_sheet.json": None,
    }
