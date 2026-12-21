"""Build the analytical tables that every later calculation reads from."""
import duckdb

from src.config import PROJECT_ROOT, Settings, load_settings

MARTS_SQL = PROJECT_ROOT / "sql" / "marts" / "build_marts.sql"
MARTS = {
    "fact_orders": "order_id",
    "dim_customers": "customer_id",
    "dim_stores": "store_id",
    "dim_riders": "rider_id",
    "dim_rider_cost": "order_hour",
}
SOURCES = {
    "customers": "customers.csv",
    "stores": "stores.csv",
    "riders": "riders.csv",
    "assignments": "experiment_assignment.csv",
    "rider_costs": "cost_rider_by_hour.csv",
}


def quoted(path) -> str:
    """Make a file path safe to place inside a SQL string."""
    return "'" + path.as_posix().replace("'", "''") + "'"


def check_marts(con) -> dict[str, int]:
    """Stop on duplicate keys, lost or multiplied orders, or missing joins."""
    counts = {}
    for table, key in MARTS.items():
        rows, keys = con.execute(
            f"SELECT count(*), count(DISTINCT {key}) FROM {table}"
        ).fetchone()
        if rows != keys:
            raise ValueError(f"{table}: {rows} rows but {keys} unique {key}")
        counts[table] = rows

    clean_rows = con.execute("SELECT count(*) FROM orders_clean").fetchone()[0]
    if counts["fact_orders"] != clean_rows:
        raise ValueError("A join added or removed orders")

    missing = con.execute(
        "SELECT count(*) FROM fact_orders "
        "WHERE experiment_group IS NULL OR store_night_enabled IS NULL"
    ).fetchone()[0]
    if missing:
        raise ValueError(f"{missing} orders have no assignment or store")
    return counts


def build_marts(settings: Settings) -> dict:
    """Create the Parquet tables from the clean orders and reference files."""
    with duckdb.connect() as con:
        clean = settings.processed_dir / "orders_clean.parquet"
        con.execute(
            f"CREATE TABLE orders_clean AS SELECT * FROM read_parquet({quoted(clean)})"
        )
        for table, file_name in SOURCES.items():
            path = quoted(settings.raw_dir / file_name)
            con.execute(
                f"CREATE TABLE {table} AS SELECT * FROM "
                f"read_csv({path}, header = true, all_varchar = true)"
            )

        # Night delivery launched on the first date that has a night order.
        launch_date = con.execute(
            "SELECT min(order_date) FROM orders_clean WHERE is_night"
        ).fetchone()[0]
        if launch_date is None:
            raise ValueError("No night orders, so the launch date is unknown")
        con.execute(
            f"CREATE TABLE params AS SELECT DATE '{launch_date}' AS launch_date"
        )

        con.execute(MARTS_SQL.read_text(encoding="utf-8"))
        counts = check_marts(con)

        for table, key in MARTS.items():
            target = quoted(settings.processed_dir / f"{table}.parquet")
            con.execute(
                f"COPY (SELECT * FROM {table} ORDER BY {key}) "
                f"TO {target} (FORMAT PARQUET)"
            )
        last_date = con.execute("SELECT max(order_date) FROM fact_orders").fetchone()[0]

    return {
        "launch_date": str(launch_date),
        "last_order_date": str(last_date),
        "row_counts": counts,
    }


if __name__ == "__main__":
    print(build_marts(load_settings()))
