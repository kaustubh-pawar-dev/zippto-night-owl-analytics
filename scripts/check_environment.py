"""Check that the project environment is correct before any analysis runs."""
import sys
from importlib.metadata import version
from io import BytesIO

import duckdb
import pandas as pd
import plotly
import pypdf
import pytest
import reportlab
import scipy
import statsmodels.api
import streamlit

PACKAGES = [
    "pandas", "numpy", "scipy", "statsmodels", "duckdb", "pyarrow",
    "streamlit", "plotly", "pytest", "pytest-cov", "reportlab", "pypdf",
]


def main() -> None:
    assert sys.version_info[:2] == (3, 12), "Python 3.12 is required"
    assert sys.prefix != sys.base_prefix, "Run with the .venv interpreter"

    for name in PACKAGES:
        print(f"{name}=={version(name)}")

    # DuckDB can query a pandas DataFrame by its variable name.
    sample = pd.DataFrame({"x": [1, 2, 3]})
    assert duckdb.sql("SELECT SUM(x) FROM sample").fetchone()[0] == 6

    # Parquet round trip in memory, so no temporary file is left behind.
    buffer = BytesIO()
    sample.to_parquet(buffer)
    buffer.seek(0)
    assert pd.read_parquet(buffer).equals(sample)

    print("ENVIRONMENT OK")


if __name__ == "__main__":
    main()
