"""Conversion and order frequency: free delivery versus control."""
from pathlib import Path

import pandas as pd

from src.config import Settings, load_settings
from src.experimentation.design import OUTPUT_DIR
from src.experimentation.effects import customer_outcomes, effect_table

# label: (customer-level column, is it a yes/no outcome)
METRICS = {
    "Night conversion (>=1 night order)": ("night_converted", True),
    "Night orders per assigned customer": ("night_orders", False),
    "Night repeat (>=2 night orders, of assigned)": ("night_repeat", True),
    "Day orders per assigned customer": ("day_orders", False),
    "All orders per assigned customer": ("all_orders", False),
    "Purchase conversion (>=1 order, any time)": ("any_converted", True),
}


def build_conversion(settings: Settings, output_dir: Path = OUTPUT_DIR) -> pd.DataFrame:
    """Estimate each metric on every assigned customer and save the table."""
    customers = pd.read_parquet(settings.processed_dir / "dim_customers.parquet")
    orders = pd.read_parquet(settings.processed_dir / "fact_order_economics.parquet")
    outcomes = customer_outcomes(customers, orders)

    table = effect_table(outcomes, METRICS, settings.random_seed)
    output_dir.mkdir(parents=True, exist_ok=True)
    table.to_csv(output_dir / "conversion_frequency.csv", index=False)
    return table


if __name__ == "__main__":
    pd.set_option("display.width", 250, "display.max_columns", 20)
    print(build_conversion(load_settings()).round(4).to_string(index=False))
