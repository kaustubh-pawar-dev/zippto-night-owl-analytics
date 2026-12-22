"""Run the twelve business-question SQL files and save the answers."""
import json
from pathlib import Path

import duckdb
import pandas as pd

from src.cleaning.build_marts import quoted
from src.config import PROJECT_ROOT, Settings, load_settings
from src.economics.model import load_cost_model

QUESTIONS_DIR = PROJECT_ROOT / "sql" / "business_questions"
OUTPUT_DIR = PROJECT_ROOT / "outputs" / "business_answers"
STATED_LAUNCH_DATE = "2026-09-28"  # given in the assessment's question definitions
PARQUET_TABLES = ("fact_orders", "dim_rider_cost", "dim_customers", "fact_store_night")


def connect(settings: Settings) -> duckdb.DuckDBPyConnection:
    """Open DuckDB with every table the question files read."""
    model = load_cost_model(settings.raw_dir)
    con = duckdb.connect()
    for name in PARQUET_TABLES:
        path = quoted(settings.processed_dir / f"{name}.parquet")
        con.execute(f"CREATE VIEW {name} AS SELECT * FROM read_parquet({path})")
    raw = quoted(settings.raw_dir / "orders.csv")
    con.execute(
        f"CREATE VIEW raw_orders AS SELECT * FROM "
        f"read_csv({raw}, header = true, all_varchar = true)"
    )
    con.register("cost_params", pd.DataFrame([{
        "goods_margin": model.goods_margin,
        "packaging_cost": model.packaging_cost,
    }]))
    launch = con.execute(
        "SELECT min(order_date) FROM fact_orders WHERE is_night"
    ).fetchone()[0]
    if str(launch) != STATED_LAUNCH_DATE:
        raise ValueError(f"Launch date {launch} differs from the brief")
    con.execute(f"CREATE TABLE params AS SELECT DATE '{launch}' AS launch_date")
    return con


def run_question(con, number: int) -> pd.DataFrame:
    """Execute one question file and return its result."""
    sql = (QUESTIONS_DIR / f"q{number:02d}.sql").read_text(encoding="utf-8")
    return con.execute(sql).df()


def run_all(settings: Settings, output_dir: Path = OUTPUT_DIR) -> dict[int, pd.DataFrame]:
    """Run all twelve questions and save one CSV each."""
    output_dir.mkdir(parents=True, exist_ok=True)
    with connect(settings) as con:
        results = {n: run_question(con, n) for n in range(1, 13)}
    for number, frame in results.items():
        frame.to_csv(output_dir / f"q{number:02d}.csv", index=False)
    return results


def headline(results: dict[int, pd.DataFrame]) -> dict[str, object]:
    """The single value or ranking each question asks for."""
    r = results
    seg = lambda n, col: dict(zip(r[n]["segment"], r[n][col]))
    return {
        "Q1 delivered orders": int(r[1]["delivered_orders"].iloc[0]),
        "Q2 net GMV by city (ranked)": dict(zip(r[2]["city"], r[2]["net_gmv"])),
        "Q3 night share %": float(r[3]["night_share_pct"].iloc[0]),
        "Q4 AOV": seg(4, "aov"),
        "Q5 on-time %": seg(5, "on_time_pct"),
        "Q6 CM per order": seg(6, "cm_per_order"),
        "Q6 CM per order after refunds": seg(6, "cm_after_refunds_per_order"),
        "Q7 most negative city": r[7]["city"].iloc[0],
        "Q7 CM per night order": dict(zip(r[7]["city"], r[7]["cm_per_night_order"])),
        "Q8 night repeat %": float(r[8]["night_repeat_pct"].iloc[0]),
        "Q9 refund rate %": seg(9, "refund_rate_pct"),
        "Q10 duplicate rows removed": int(r[10]["duplicate_rows_removed"].iloc[0]),
        "Q11 UTC raw rows": int(r[11]["utc_rows"].iloc[0]),
        "Q12 night orders per user": dict(
            zip(r[12]["experiment_group"], r[12]["night_orders_per_user"])
        ),
        "Q12 lift %": float(
            r[12].loc[r[12]["experiment_group"] == "free_delivery",
                      "lift_vs_control_pct"].iloc[0]
        ),
    }


if __name__ == "__main__":
    answers = headline(run_all(load_settings()))
    (OUTPUT_DIR / "headline_answers.json").write_text(
        json.dumps(answers, indent=2, default=str), encoding="utf-8"
    )
    for name, value in answers.items():
        print(f"{name}: {value}")
