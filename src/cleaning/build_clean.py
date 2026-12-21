"""Remove duplicates, set aside test orders and attach refunds to their orders."""
from decimal import Decimal

import pandas as pd

from src.cleaning.normalise import connect_with_raw_orders, create_staging
from src.config import PROJECT_ROOT, Settings, load_settings
from src.ingestion.inventory import extract_raw_files

CLEAN_SQL = PROJECT_ROOT / "sql" / "cleaning" / "clean_orders.sql"
# Fields that must agree between rows sharing an order ID.
MUST_AGREE = [
    "customer_id", "store_id", "rider_id", "city", "created_at_utc", "status",
    "gmv", "discount", "delivery_fee", "promo_code", "promised_minutes",
    "delivered_minutes", "is_test",
]


def check_no_conflicts(con) -> None:
    """Stop if duplicates disagree, because picking one would be guesswork."""
    fields = ", ".join(MUST_AGREE)
    conflicts = con.execute(
        f"SELECT count(*) FROM (SELECT order_id FROM "
        f"(SELECT DISTINCT order_id, {fields} FROM stg_orders) "
        f"GROUP BY order_id HAVING count(*) > 1)"
    ).fetchone()[0]
    if conflicts:
        raise ValueError(f"{conflicts} order IDs have conflicting values")


def totals(con, source: str) -> tuple[int, Decimal]:
    """Row count and signed GMV for a table or filtered table."""
    return con.execute(
        f"SELECT count(*), coalesce(sum(gmv), 0) FROM {source}"
    ).fetchone()


def check_no_order_lost(con) -> None:
    """Every order ID in the raw data must survive deduplication exactly once."""
    expected = con.execute(
        "SELECT count(DISTINCT order_id) FROM stg_orders"
    ).fetchone()[0]
    kept, kept_ids = con.execute(
        "SELECT count(*), count(DISTINCT order_id) FROM unique_orders"
    ).fetchone()
    if not kept == kept_ids == expected:
        raise ValueError(f"Expected {expected} orders, kept {kept} ({kept_ids} IDs)")


def reconcile(con) -> pd.DataFrame:
    """Show rows and GMV at every stage and prove that nothing went missing."""
    removals = [
        ("Exact duplicate rows", "duplicate_audit WHERE reason = 'exact_duplicate'"),
        ("Other repeated order IDs",
         "duplicate_audit WHERE reason = 'repeated_order_id'"),
        ("Test orders", "test_audit"),
        ("Refund rows moved to refund_amount",
         "(SELECT -refund_amount AS gmv FROM refund_rows)"),
    ]
    rows, gmv = totals(con, "stg_orders")
    records = []
    for stage, source in removals:
        removed_rows, removed_gmv = totals(con, source)
        records.append(
            (stage, rows, removed_rows, rows - removed_rows,
             gmv, removed_gmv, gmv - removed_gmv)
        )
        rows, gmv = rows - removed_rows, gmv - removed_gmv

    if (rows, gmv) != totals(con, "orders_clean"):
        raise ValueError("Clean table does not reconcile with the raw data")

    return pd.DataFrame(
        records,
        columns=["stage", "rows_before", "rows_removed", "rows_after",
                 "gmv_before", "gmv_removed", "gmv_after"],
    )


def refund_summary(con) -> pd.DataFrame:
    """Count full, partial and unmatched refunds and their value."""
    return con.execute("""
        SELECT CASE WHEN o.order_id IS NULL THEN 'unmatched'
                    WHEN r.refund_amount >= o.gmv THEN 'full'
                    ELSE 'partial' END AS refund_type,
               count(*) AS refunds,
               sum(r.refund_amount) AS refund_value,
               count(*) FILTER (
                   WHERE r.refund_amount > o.gmv - o.discount
               ) AS above_amount_after_discount
        FROM refund_rows r
        LEFT JOIN orders_clean o ON o.order_id = r.original_order_id
        GROUP BY refund_type
        ORDER BY refund_type
    """).df()


def run(settings: Settings) -> dict:
    """Build the clean orders table, the audit files and the reconciliation."""
    extract_raw_files(settings)
    audit_dir = settings.processed_dir / "audit"
    audit_dir.mkdir(parents=True, exist_ok=True)
    settings.quality_output_dir.mkdir(parents=True, exist_ok=True)

    with connect_with_raw_orders(settings.raw_dir, settings) as con:
        create_staging(con)
        check_no_conflicts(con)
        con.execute(CLEAN_SQL.read_text(encoding="utf-8"))
        check_no_order_lost(con)

        reconciliation = reconcile(con)
        refunds = refund_summary(con)

        # Row-level files stay under data/, which Git ignores.
        exports = {
            "orders_clean": settings.processed_dir / "orders_clean.parquet",
            "duplicate_audit": audit_dir / "duplicate_audit.parquet",
            "test_audit": audit_dir / "test_audit.parquet",
            "unmatched_refunds": audit_dir / "unmatched_refunds.parquet",
        }
        for table, path in exports.items():
            target = path.as_posix().replace("'", "''")
            con.execute(f"COPY {table} TO '{target}' (FORMAT PARQUET)")

    out = settings.quality_output_dir
    reconciliation.to_csv(out / "reconciliation.csv", index=False)
    refunds.to_csv(out / "refund_summary.csv", index=False)
    return {"reconciliation": reconciliation, "refunds": refunds}


if __name__ == "__main__":
    for table in run(load_settings()).values():
        print(table.to_string(index=False))
        print()
