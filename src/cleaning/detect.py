"""Run the data quality checks and save an issue register. Nothing is fixed here."""
import json
from pathlib import Path

import duckdb
import pandas as pd

from src.config import PROJECT_ROOT, Settings, load_settings
from src.ingestion.inventory import extract_raw_files

CHECKS_SQL = PROJECT_ROOT / "sql" / "quality" / "issue_checks.sql"
TABLES = {
    "orders": "orders.csv",
    "customers": "customers.csv",
    "stores": "stores.csv",
    "riders": "riders.csv",
    "assignments": "experiment_assignment.csv",
}


def run_order_checks(raw_dir: Path) -> pd.DataFrame:
    """Load the CSVs as text into DuckDB and run every SQL check."""
    with duckdb.connect() as con:
        for table, file_name in TABLES.items():
            path = (raw_dir / file_name).as_posix().replace("'", "''")
            con.execute(
                f"CREATE TABLE {table} AS SELECT * FROM "
                f"read_csv('{path}', header = true, all_varchar = true)"
            )
        return con.execute(CHECKS_SQL.read_text(encoding="utf-8")).df()


def check_costs(raw_dir: Path) -> pd.DataFrame:
    """Validate the hourly rider costs and the cost sheet values."""
    hourly = pd.read_csv(raw_dir / "cost_rider_by_hour.csv")
    sheet = json.loads((raw_dir / "cost_sheet.json").read_text(encoding="utf-8-sig"))

    bad_hours = len(set(range(24)) ^ set(hourly["hour"]))
    bad_hours += int(hourly["hour"].duplicated().sum())
    bad_rider_costs = int((~(hourly["rider_cost_per_order"] > 0)).sum())
    keys = [
        "gross_margin_on_goods",
        "packaging_cost_per_order",
        "night_store_cost_per_store_per_night_inr",
    ]
    bad_values = sum(
        not isinstance(sheet.get(key), (int, float)) or sheet[key] <= 0 for key in keys
    )
    bad_values += int(sheet.get("gross_margin_on_goods", 0) > 1)

    return pd.DataFrame(
        [
            ["DQ27", "costs", "Missing, extra or repeated rider cost hour",
             "Hours must be 0 to 23 once each", bad_hours],
            ["DQ28", "costs", "Invalid rider cost", "Cost not above zero", bad_rider_costs],
            ["DQ29", "costs", "Invalid cost sheet value",
             "Missing, not positive, or margin above 1", bad_values],
        ],
        columns=["check_id", "category", "issue", "detection_rule", "rows_affected"],
    )


def build_issue_register(settings: Settings) -> pd.DataFrame:
    """Run all checks, including those that find nothing, and save the result."""
    extract_raw_files(settings)
    register = pd.concat(
        [run_order_checks(settings.raw_dir), check_costs(settings.raw_dir)],
        ignore_index=True,
    ).sort_values("check_id", ignore_index=True)
    register["rows_affected"] = register["rows_affected"].astype(int)
    register["result"] = register["rows_affected"].map(
        lambda count: "found" if count else "not found"
    )
    settings.quality_output_dir.mkdir(parents=True, exist_ok=True)
    register.to_csv(settings.quality_output_dir / "issue_register.csv", index=False)
    return register


if __name__ == "__main__":
    table = build_issue_register(load_settings())
    for row in table.itertuples():
        print(f"{row.check_id}  {row.rows_affected:>7}  {row.issue}")
