"""Load and validate project settings. All modules read settings from here."""
import json
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SETTINGS_PATH = PROJECT_ROOT / "config" / "settings.json"


@dataclass(frozen=True)
class Settings:
    raw_zip: Path
    raw_dir: Path
    processed_dir: Path
    quality_output_dir: Path
    raw_files: tuple[str, ...]
    business_timezone: str
    night_start_hour: int
    night_end_hour: int
    random_seed: int

    def is_night_hour(self, hour: int) -> bool:
        """Return True for a local hour inside the window (end is excluded)."""
        return self.night_start_hour <= hour < self.night_end_hour


def load_settings(path: Path = SETTINGS_PATH) -> Settings:
    """Read the JSON settings file and fail early if a value is invalid."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))

    start = data["night_window"]["start_hour"]
    end = data["night_window"]["end_hour"]
    if not 0 <= start < end <= 24:
        raise ValueError(f"Invalid night window: {start} to {end}")

    # Raises an error if the timezone name does not exist.
    ZoneInfo(data["business_timezone"])

    # Paths in the file are relative, so the project works on any machine.
    paths = {name: PROJECT_ROOT / value for name, value in data["paths"].items()}

    return Settings(
        **paths,
        raw_files=tuple(data["raw_files"]),
        business_timezone=data["business_timezone"],
        night_start_hour=start,
        night_end_hour=end,
        random_seed=data["random_seed"],
    )
