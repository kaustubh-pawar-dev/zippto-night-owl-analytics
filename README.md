# Zippto Night Owl Analytics

Are midnight-to-4 AM grocery orders making or losing money?

**Live dashboard:** https://zippto-night-owl-analytics-2tqxtnhideyjhfr8pfd5w7.streamlit.app/

**Reports:** [CFO memo](reports/CFO_memo.pdf) · [Full report](reports/Zippto_report.pdf) · [AI judgment report](reports/AI_judgment_report.pdf)

## Findings (28 September to 22 November 2026, delivered orders)

- A night order loses INR 21.52 of contribution margin; a day order makes INR 97.17.
- Hyderabad (-52.14) and Gurugram (-50.65) lose the most per night order.
- Free delivery raised night orders per assigned user by 14.85% on average, but the effect was about zero by week 8.
- Recommendation: charge the night fee again, close night service in Gurugram and Hyderabad in stages, and review Mumbai and Bengaluru after 8 weeks.

## How it works

Raw files → Python ingestion → DuckDB SQL cleaning and marts → pandas checks → Parquet tables → Streamlit and Plotly dashboard.

| Folder | Contents |
|---|---|
| `src/`, `sql/` | Pipeline, economics, experiment and dashboard code |
| `config/` | Cost, city and dashboard settings |
| `dashboard_data/` | Derived tables behind the dashboard |
| `outputs/`, `docs/` | Results, definitions, logs and test evidence |
| `reports/` | Memo and reports |
| `tests/` | Automated tests |

## Run the dashboard (Windows PowerShell)

    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
    .\.venv\Scripts\python.exe -m streamlit run app.py

## Tests and reports

    .\.venv\Scripts\python.exe -m pytest -m "not slow"
    .\.venv\Scripts\python.exe scripts\build_reports.py

Tests that need the raw data are skipped when it is absent.

## Rebuild from the raw data

The dataset is not included. Place `zippto_night_owl_v1.zip` in `data/raw/`, then:

    .\.venv\Scripts\python.exe -m src.pipeline
    .\.venv\Scripts\python.exe -m src.dashboard.data_prep

See [DATA_NOTICE.md](DATA_NOTICE.md) for what derived data is shared and why.

## Definitions and limits

Definitions are in [docs/metric_definitions.md](docs/metric_definitions.md). The headline margin follows the cost sheet formula; a second figure also removes margin on refunded goods (the version of net revenue written in that definitions file). The data covers 8 weeks of night service and cannot show how closing it would affect daytime orders.
