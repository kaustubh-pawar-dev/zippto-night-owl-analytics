"""Extract the raw ZIP and record what each source file contains."""
import csv
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from src.config import Settings, load_settings

EXPECTED_COLUMNS = {
    "orders.csv": [
        "order_id", "customer_id", "store_id", "rider_id", "city",
        "created_at", "source_system", "status", "gmv", "discount",
        "delivery_fee", "promo_code", "promised_minutes",
        "delivered_minutes", "is_test",
    ],
    "customers.csv": ["customer_id", "city", "signup_date"],
    "stores.csv": ["store_id", "city", "night_enabled"],
    "riders.csv": ["rider_id", "city"],
    "experiment_assignment.csv": [
        "customer_id", "experiment_group", "assigned_at",
    ],
    "cost_rider_by_hour.csv": ["hour", "rider_cost_per_order"],
}


def extract_raw_files(settings: Settings) -> list[Path]:
    """Extract only the expected files. Other ZIP entries are ignored."""
    with ZipFile(settings.raw_zip) as archive:
        missing = set(settings.raw_files) - set(archive.namelist())
        if missing:
            raise FileNotFoundError(f"Missing from ZIP: {sorted(missing)}")

        settings.raw_dir.mkdir(parents=True, exist_ok=True)
        paths = []
        for name in settings.raw_files:
            target = settings.raw_dir / name
            target.write_bytes(archive.read(name))
            paths.append(target)
    return paths


def describe_file(path: Path) -> dict:
    """Return size, hash and shape of one file without changing it."""
    content = path.read_bytes()
    record = {
        "file": path.name,
        "bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
        "rows": None,
        "columns": [],
    }

    if path.suffix == ".json":
        record["columns"] = list(json.loads(content.decode("utf-8-sig")))
        return record

    # The csv module counts records correctly even with quoted line breaks.
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle)
        record["columns"] = next(reader)
        record["rows"] = sum(1 for _ in reader)

    expected = EXPECTED_COLUMNS.get(path.name)
    if expected and record["columns"] != expected:
        raise ValueError(f"Unexpected columns in {path.name}: {record['columns']}")
    return record


def build_inventory(settings: Settings) -> list[dict]:
    """Extract, describe every file and save the result as JSON."""
    records = [describe_file(path) for path in extract_raw_files(settings)]
    settings.quality_output_dir.mkdir(parents=True, exist_ok=True)
    output = settings.quality_output_dir / "source_inventory.json"
    output.write_text(json.dumps(records, indent=2), encoding="utf-8")
    return records


if __name__ == "__main__":
    for item in build_inventory(load_settings()):
        rows = "-" if item["rows"] is None else item["rows"]
        print(
            f"{item['file']:<28} rows={rows:<7} "
            f"columns={len(item['columns']):<3} bytes={item['bytes']}"
        )
