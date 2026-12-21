# Zippto Night Owl Analytics

Profitability and free-delivery experiment analysis for midnight-to-4 AM grocery delivery.

**Status:** in development. No findings are published yet.

## Setup (Windows PowerShell)

    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
    .\.venv\Scripts\python.exe .\scripts\check_environment.py
    .\.venv\Scripts\python.exe -m pytest

## Data

The assessment dataset is not included in this repository.
Place `zippto_night_owl_v1.zip` in `data/raw/`.
