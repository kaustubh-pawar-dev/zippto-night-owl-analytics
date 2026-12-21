"""Normalise timestamps and city names, and save the evidence for both."""
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import pandas as pd

from src.config import PROJECT_ROOT, Settings, load_settings
from src.ingestion.inventory import extract_raw_files

RULES_PATH = PROJECT_ROOT / "config" / "normalisation.json"
STAGING_SQL = PROJECT_ROOT / "sql" / "staging" / "stg_orders.sql"
EVIDENCE_SQL = PROJECT_ROOT / "sql" / "quality" / "timezone_evidence.sql"


def lookup_tables(settings: Settings) -> dict[str, pd.DataFrame]:
    """Turn the configured rules into small tables that SQL can join to."""
    rules = json.loads(RULES_PATH.read_text(encoding="utf-8"))

    hours = []
    for hour in range(24):
        labels = [
            b["label"] for b in rules["hour_bands"] if b["start"] <= hour < b["end"]
        ]
        if len(labels) != 1:
            raise ValueError(f"Hour {hour} must belong to exactly one band")
        hours.append((hour, labels[0], settings.is_night_hour(hour)))

    # India has no daylight saving, so one offset is valid for the whole dataset.
    zone = ZoneInfo(settings.business_timezone)
    offset = datetime(2026, 1, 1, tzinfo=zone).utcoffset()

    return {
        "city_map": pd.DataFrame(
            rules["city_aliases"].items(), columns=["city_key", "city"]
        ),
        "source_offsets": pd.DataFrame(
            rules["source_utc_offset_minutes"].items(),
            columns=["source_system", "utc_offset_minutes"],
        ),
        "hours": pd.DataFrame(hours, columns=["hour", "hour_band", "is_night"]),
        "params": pd.DataFrame(
            {"local_offset_minutes": [int(offset.total_seconds() // 60)]}
        ),
    }


def connect_with_raw_orders(raw_dir: Path, settings: Settings):
    """Open DuckDB with the raw orders (as text) and the lookup tables loaded."""
    con = duckdb.connect()
    path = (raw_dir / "orders.csv").as_posix().replace("'", "''")
    con.execute(
        f"CREATE TABLE raw_orders AS SELECT * FROM "
        f"read_csv('{path}', header = true, all_varchar = true)"
    )
    for name, frame in lookup_tables(settings).items():
        con.register(name, frame)
    return con


def create_staging(con) -> None:
    """Build stg_orders and refuse to continue if a source system is unknown."""
    query = STAGING_SQL.read_text(encoding="utf-8").strip().rstrip(";")
    con.execute(f"CREATE TABLE stg_orders AS {query}")
    unknown = con.execute(
        "SELECT count(*) FROM stg_orders WHERE created_at_utc IS NULL"
    ).fetchone()[0]
    if unknown:
        raise ValueError(f"{unknown} rows have an unknown source system")


def post_checks(con, raw_dir: Path) -> pd.DataFrame:
    """Checks that only make sense after time and city are normalised."""
    for name in ("stores", "customers"):
        con.register(name, pd.read_csv(raw_dir / f"{name}.csv", dtype=str))

    checks = {
        "City could not be mapped":
            "SELECT count(*) FROM stg_orders WHERE city_unmapped",
        "Order city differs from store city":
            "SELECT count(*) FROM stg_orders o JOIN stores s USING (store_id) "
            "WHERE o.city <> s.city",
        "Order city differs from customer city":
            "SELECT count(*) FROM stg_orders o JOIN customers c USING (customer_id) "
            "WHERE o.city <> c.city",
        "Order dated before customer signup":
            "SELECT count(*) FROM stg_orders o JOIN customers c USING (customer_id) "
            "WHERE o.order_date < CAST(c.signup_date AS DATE)",
        "Night order at a store that is not night-enabled":
            "SELECT count(*) FROM stg_orders o JOIN stores s USING (store_id) "
            "WHERE o.is_night AND lower(s.night_enabled) = 'false' "
            "AND NOT o.is_test AND o.status <> 'REFUNDED'",
    }
    return pd.DataFrame(
        [(name, con.execute(sql).fetchone()[0]) for name, sql in checks.items()],
        columns=["check", "raw_rows_affected"],
    )


def run(settings: Settings) -> dict:
    """Create the staging table and write the evidence files."""
    extract_raw_files(settings)
    settings.processed_dir.mkdir(parents=True, exist_ok=True)
    settings.quality_output_dir.mkdir(parents=True, exist_ok=True)

    with connect_with_raw_orders(settings.raw_dir, settings) as con:
        create_staging(con)
        target = (settings.processed_dir / "stg_orders.parquet").as_posix()
        target = target.replace("'", "''")
        con.execute(f"COPY stg_orders TO '{target}' (FORMAT PARQUET)")

        evidence = con.execute(EVIDENCE_SQL.read_text(encoding="utf-8")).df()
        mapping = con.execute(
            "SELECT city_raw, city, count(*) AS raw_rows FROM stg_orders "
            "GROUP BY city_raw, city ORDER BY city, city_raw"
        ).df()
        checks = post_checks(con, settings.raw_dir)
        rows = con.execute("SELECT count(*) FROM stg_orders").fetchone()[0]
        # First local date with a genuine night order.
        first_night = con.execute(
            "SELECT min(order_date) FROM stg_orders "
            "WHERE is_night AND NOT is_test AND status <> 'REFUNDED'"
        ).fetchone()[0]

    out = settings.quality_output_dir
    evidence.to_csv(out / "timezone_evidence.csv", index=False)
    mapping.to_csv(out / "city_mapping.csv", index=False)
    checks.to_csv(out / "post_normalisation_checks.csv", index=False)
    return {
        "rows": rows, "first_night": str(first_night),
        "evidence": evidence, "mapping": mapping, "checks": checks,
    }


if __name__ == "__main__":
    result = run(load_settings())
    print(f"staged rows: {result['rows']}")
    print(f"first night order date: {result['first_night']}")
    for name in ("evidence", "mapping", "checks"):
        print()
        print(result[name].to_string(index=False))
