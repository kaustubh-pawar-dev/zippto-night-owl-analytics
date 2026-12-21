import json

import pytest

from src.config import PROJECT_ROOT, SETTINGS_PATH, load_settings


def test_all_seven_source_files_are_listed():
    assert len(set(load_settings().raw_files)) == 7


@pytest.mark.parametrize(
    "hour, expected",
    [(23, False), (0, True), (3, True), (4, False)],
)
def test_night_window_boundaries(hour, expected):
    assert load_settings().is_night_hour(hour) is expected


def test_paths_stay_inside_the_project():
    settings = load_settings()
    for path in (settings.raw_zip, settings.raw_dir, settings.processed_dir):
        assert path.is_relative_to(PROJECT_ROOT)


def test_invalid_night_window_is_rejected(tmp_path):
    data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    data["night_window"] = {"start_hour": 4, "end_hour": 0}
    bad_file = tmp_path / "settings.json"
    bad_file.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(ValueError):
        load_settings(bad_file)
