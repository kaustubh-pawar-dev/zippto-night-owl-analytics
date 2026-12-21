"""Profile every raw file before any cleaning. Only summaries are saved."""
import json

import pandas as pd

from src.config import Settings, load_settings
from src.ingestion.inventory import extract_raw_files

NUMERIC_COLUMNS = {
    "gmv", "discount", "delivery_fee", "promised_minutes",
    "delivered_minutes", "hour", "rider_cost_per_order",
}
DATE_COLUMNS = {"created_at", "signup_date", "assigned_at"}
BUSINESS_KEYS = {
    "orders.csv": "order_id",
    "customers.csv": "customer_id",
    "stores.csv": "store_id",
    "riders.csv": "rider_id",
    "experiment_assignment.csv": "customer_id",
    "cost_rider_by_hour.csv": "hour",
}
MAX_CATEGORIES = 25


def profile_column(series: pd.Series) -> dict:
    """Summarise one text column. Values are never changed or dropped."""
    present = series.dropna()
    result = {
        "rows": len(series),
        "missing": int(series.isna().sum()),
        "unique": int(present.nunique()),
    }

    if series.name in NUMERIC_COLUMNS:
        numbers = pd.to_numeric(present, errors="coerce")
        result["invalid"] = int(numbers.isna().sum())
        result["negative"] = int((numbers < 0).sum())
        if numbers.notna().any():
            stats = numbers.quantile([0, 0.25, 0.5, 0.75, 0.99, 1])
            names = ["min", "p25", "median", "p75", "p99", "max"]
            result.update({n: round(float(v), 2) for n, v in zip(names, stats)})
            result["mean"] = round(float(numbers.mean()), 2)
    elif series.name in DATE_COLUMNS:
        # Replacing digits with 9 reveals the different timestamp formats.
        formats = present.str.replace(r"\d", "9", regex=True)
        result["formats"] = {k: int(v) for k, v in formats.value_counts().items()}
        # Calendar date as written; timezones are handled in a later step.
        dates = pd.to_datetime(present.str[:10], format="%Y-%m-%d", errors="coerce")
        result["invalid"] = int(dates.isna().sum())
        if dates.notna().any():
            result["first_date"] = str(dates.min().date())
            result["last_date"] = str(dates.max().date())
    elif result["unique"] <= MAX_CATEGORIES:
        result["values"] = {k: int(v) for k, v in present.value_counts().items()}

    return result


def profile_table(name: str, frame: pd.DataFrame) -> dict:
    """Profile one table, including duplicate rows and duplicate keys."""
    key = BUSINESS_KEYS[name]
    return {
        "rows": len(frame),
        "exact_duplicate_rows": int(frame.duplicated().sum()),
        "business_key": key,
        "duplicate_key_rows": int(frame[key].duplicated().sum()),
        "columns": {column: profile_column(frame[column]) for column in frame},
    }


def build_profile(settings: Settings) -> dict:
    """Profile all source files and write the result as JSON."""
    profile = {}
    for path in extract_raw_files(settings):
        if path.suffix == ".json":
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            profile[path.name] = {
                "keys": {k: type(v).__name__ for k, v in data.items()}
            }
            continue
        # Read as text so pandas cannot silently convert or repair anything.
        frame = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])
        profile[path.name] = profile_table(path.name, frame)

    settings.quality_output_dir.mkdir(parents=True, exist_ok=True)
    output = settings.quality_output_dir / "profile.json"
    output.write_text(json.dumps(profile, indent=2), encoding="utf-8")
    return profile


if __name__ == "__main__":
    result = build_profile(load_settings())
    for file_name, table in result.items():
        if "rows" not in table:
            print(f"{file_name}: keys={list(table['keys'])}")
            continue
        print(
            f"{file_name}: rows={table['rows']} "
            f"exact_dups={table['exact_duplicate_rows']} "
            f"dup_keys={table['duplicate_key_rows']}"
        )
    orders = result["orders.csv"]["columns"]
    print("missing delivered_minutes:", orders["delivered_minutes"]["missing"])
    print("negative gmv:", orders["gmv"]["negative"])
    print("city spellings:", orders["city"]["unique"])
    print("timestamp formats:", orders["created_at"]["formats"])
