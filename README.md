# Zippto Night Owl Analytics

Are midnight-to-4 AM grocery orders making or losing money?

**Live dashboard:** https://zippto-night-owl-analytics-2tqxtnhideyjhfr8pfd5w7.streamlit.app/

**Reports:** [CFO memo](reports/CFO_memo.pdf) · [Full report](reports/Zippto_report.md) · [AI judgment report](reports/AI_judgment_report.pdf)

## Findings (28 September to 22 November 2026, delivered orders)

- A night order loses INR 21.52 of contribution margin; a day order makes INR 97.17.
- Hyderabad (-52.14) and Gurugram (-50.65) lose the most per night order.
- Free delivery raised night orders per assigned user by 14.85% on average, but the effect was about zero by week 8.
- Recommendation: charge the night fee again, close night service in Gurugram and Hyderabad in stages, and review Mumbai and Bengaluru after 8 weeks.

## Daytime habit analysis (bonus)

Did customers who ordered at night change their daytime ordering? Eligible customers are those who signed up by 3 August 2026. Night customers placed at least one delivered night order in the 8 weeks after launch; all others are never-night. The table shows relative changes in delivered daytime measures from the 8 weeks before launch to the 8 weeks after (all cities).

**All eligible customers** (8,968 night, 33,032 never-night)

| Measure | Night | Never-night | Gap (percentage points) |
|---|---|---|---|
| Orders per customer | -0.43% | +1.12% | -1.55 |
| GMV per customer | -0.73% | +0.87% | -1.60 |
| Contribution margin per customer | -0.69% | +0.79% | -1.48 |
| Repeat rate (2+ orders) | -0.70% | +1.11% | -1.81 |

**Only customers with a daytime order before launch** (7,775 night, 28,469 never-night)

| Measure | Night | Never-night | Gap (percentage points) |
|---|---|---|---|
| Orders per customer | -5.10% | -4.08% | -1.02 |
| GMV per customer | -5.38% | -4.36% | -1.02 |
| Contribution margin per customer | -5.34% | -4.45% | -0.89 |
| Repeat rate (2+ orders) | -6.73% | -5.61% | -1.12 |

Selecting on earlier orders makes a fall likely for both groups, so compare the groups in the second table rather than reading the fall as an effect.

This is observational: customers chose whether to order at night, so a gap is not proof that night delivery caused it. The never-night group includes customers with no orders. No significance test was run.

## Night demand forecast (bonus)

How many delivered night orders might each city see in the four weeks after the observed data? A night order is one placed from 00:00 to 04:00 IST. The series covers 56 days (28 September to 22 November 2026), four cities and 29,343 delivered night orders, with zero-order days kept.

This is a **retrospective forecast** for 23 November to 20 December 2026. That period has passed and its actual orders are not in the data, so the accuracy for it is unknown.

**Method selection.** Six methods were trained on the first 14, 21 and 28 days and each tested on the following 28 days. The rule starts with the simplest method and switches to a more complex one only if it lowers city-level WAPE by at least 5% and wins at least two of the three windows. The 7-day moving average was selected.

| Method (mean of three windows) | City MAE | City RMSE | City WAPE | City bias | All-city WAPE |
|---|---|---|---|---|---|
| Last value | 12.24 | 15.91 | 9.54% | +4.27% | 5.16% |
| **7-day moving average** | **9.44** | **12.47** | **7.36%** | **+3.15%** | **4.52%** |
| Seasonal naive | 12.31 | 16.19 | 9.59% | +3.15% | 5.39% |
| Weekday average | 11.79 | 15.54 | 9.19% | +6.30% | 6.52% |
| Exponential smoothing | 11.07 | 14.45 | 8.62% | +6.61% | 6.76% |
| Damped trend | 10.38 | 13.52 | 8.09% | +0.79% | 4.25% |

Damped trend has a slightly lower all-city WAPE, but the method is selected on city-level WAPE.

**Forecast**

| City | Daily forecast | Approximate daily 80% range | Four-week total |
|---|---|---|---|
| Bengaluru | 174.7 | 148.2 to 184.2 | 4,892 |
| Mumbai | 158.7 | 140.4 to 172.7 | 4,444 |
| Gurugram | 88.4 | 73.5 to 92.3 | 2,476 |
| Hyderabad | 83.6 | 70.7 to 90.4 | 2,340 |
| All cities | 505.4 | Not shown | 14,152 |

**Range check.** A range is built from the errors of two windows and tested on the third. It is shown only if pooled coverage is between 70% and 90%. Single-city coverage was 74.4% (shown); all-city coverage was 64.3% (not shown). Coverage was much weaker in the latest window (trained on 28 days): 53.6% to 75.0% by city and 35.7% for all cities.

**Limits.**

- Eight weeks of data cannot establish monthly or yearly seasonality.
- The forecast is flat and does not model weekdays, holidays or promotions.
- Backtest windows overlap, and the method was chosen on the same windows used to score it, so errors may be optimistic.
- Ranges are approximate, not guaranteed intervals, and daily ranges cannot be added into a four-week range.

To rebuild the forecast files:

    .\.venv\Scripts\python.exe -m src.analytics.night_forecast
    .\.venv\Scripts\python.exe -m src.analytics.forecast_backtest
    .\.venv\Scripts\python.exe -m src.analytics.forecast_outlook

## Ask the Data (bonus)

The **Ask the Data** page answers plain-English questions about delivered orders. It is rule-based, not a language model, and needs no API key.

**Measures:** orders, GMV, net GMV, average order value, contribution margin (total or per order), refund rate, on-time rate, night order share, active customers and repeat rate.

**Filters:** city, date or date range, week, hour band, night or day, experiment group, and before or since launch. If a question names no date or period, the answer usually covers the period since launch and says so. A weekly breakdown covers all weeks.

**Saved results:** it can also quote the 12 assessment answers (for example `q10`), the saved night demand forecast and the saved free delivery experiment results.

Example questions:

- Which city has the most negative margin per night order?
- Contribution margin night vs day
- GMV in Mumbai from 1 October to 7 October
- Weekly orders
- Repeat rate for night orders
- Did free delivery work?

**How it stays safe.**

- A question with a word it cannot account for is declined, not guessed.
- Question text never becomes SQL. Queries come from fixed templates, column names are checked against allow-lists and filter values are bound as parameters.
- The in-memory DuckDB connection has external access disabled and its configuration locked. Customer keys are used only for counting and are not shown.
- Calculated answers show the definition, supporting figures and query under "How this was calculated".

**Limits.**

- One measure, one date range and one breakdown per question. Follow-ups such as "and Mumbai?" are not read.
- Customer measures need whole weeks, Monday to Sunday.
- The sidebar filters do not apply; name the filter in the question.
- Only English wording that matches its vocabulary is understood, so some reasonable questions are declined.
- Filtered experiment group figures are descriptive, not an experiment test.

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
    .\.venv\Scripts\python.exe -m src.economics.orders
    .\.venv\Scripts\python.exe -m src.economics.store_nights
    .\.venv\Scripts\python.exe -m src.dashboard.data_prep

See [DATA_NOTICE.md](DATA_NOTICE.md) for what derived data is shared and why.

## Definitions and limits

Definitions are in [docs/metric_definitions.md](docs/metric_definitions.md). The headline margin follows the cost sheet formula; a second figure also removes margin on refunded goods (the version of net revenue written in that definitions file). The data covers 8 weeks of night service and cannot show how closing it would affect daytime orders.
