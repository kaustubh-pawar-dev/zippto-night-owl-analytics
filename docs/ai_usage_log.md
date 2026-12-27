# AI usage log

## 2026-12-21, Step 1: environment check
- AI provided: PowerShell verification commands.
- AI mistake: assumed 'code --version' would run the VS Code command-line launcher.
- Detected by: running it; PowerShell raised 'Cannot index into a null array'.
- Cause: Code.exe came before bin\code.cmd on PATH.
- Fix: called code.cmd by its full path; version 1.151.0 confirmed.
- My check: compared the evidence file after the fix.

## 2026-12-21, Steps 2-3: evidence file encoding
- AI mistake: used Tee-Object for evidence without accounting for UTF-16 output in Windows PowerShell.
- Detected by: AI review before the first commit, confirmed by checking the file's first bytes.
- Fix: converted the evidence files to UTF-8.

## 2026-12-21, Step 9: deduplication SQL
- AI mistake 1: the first draft ranked exact copies and order IDs in one pass and silently dropped 561 order IDs.
- Detected by: AI pre-delivery test comparing removed rows with counts from the Step 7 checks. Reconciliation had passed.
- AI mistake 2: the first fix used PARTITION BY COLUMNS(*), which did not group identical rows as intended. Reconciliation stopped it.
- Fix: DISTINCT first, then one row per ID; EXCEPT ALL for the audit; added a check that every order ID survives.
- The faulty drafts were never run on my machine.

## 2026-12-21, Step 21: baseline balance test
- AI mistake: the first draft of the combined balance test left out the "ordered before launch" column. It gave p = 0.066, which looked fine and hid an imbalance.
- Detected by: investigating why that single column had p = 0.0017 and re-running the joint test with it included (p = 0.0009).
- Fix: included the column, added a Holm correction and a permutation check over all nine comparisons.
- Human judgment: deciding to report the imbalance and adjust for it, instead of saying "randomisation passed".

## 2026-12-22, Step 26: robustness scenario for the timezone assumption
- AI mistake: the first draft kept whichever raw timestamp appeared first in the file for orders logged by both systems (1,547 orders). Which row came first can differ between machines.
- Detected by: the same scenario gave 13.54% on my machine and 13.51% on the reviewer's copy; tracing the difference found the order-dependent step.
- Fix: sort by order, source system and timestamp first, so the app record is kept, matching the pipeline. Shuffling the rows no longer changes the result.

## 2026-12-27, Bonus B1: daytime habit analysis
- AI provided: src/analytics/daytime_habit.py, tests/test_daytime_habit.py, src/dashboard/daytime.py, tests/test_daytime_page.py, the app.py page integration and documentation wording.
- Error found: handover notes labelled Mumbai, "Ordered by day before launch" figures as the all-customers results.
- Detected by: AI recalculation from summary.csv while reviewing my browser screenshots.
- Fix: documentation reports both views separately for all cities; no code change.
- My check: ran the tests, checked the page in the browser and downloaded the CSV, which AI compared with the summary data.


## 2026-12-27, Bonus B2 steps 1-3: demand series, backtest and forecast
- AI assistance (Claude): helped implement src/analytics/night_forecast.py (daily demand aggregation), src/analytics/forecast_backtest.py (chronological backtesting and model comparison) and src/analytics/forecast_outlook.py (four-week forecast and approximate ranges).
- My check: ran the commands and tests locally and reviewed the generated outputs.

## 2026-12-27, Bonus B2: forecast dashboard page and documentation
- AI provided (Claude): src/dashboard/forecast.py, tests/test_forecast_page.py, the app.py page integration, the page count update in tests/test_daytime_page.py and this documentation.
- AI review of the earlier forecast steps: reran the tests and regenerated the outputs. Found that pooled range coverage (74.4%) hides weaker coverage in the latest window; this is now stated on the page and in the README.
- AI mistake: the first version of the chart used default colours, so two cities were both blue and a city's colour changed with the filter.
- Detected by: AI review of my browser screenshots.
- Fix: one fixed colour per city, with a test.
- My check: ran the page tests and the fast suite, and checked the first version of the page in the browser.

## 2026-12-27, Bonus B3: Ask the Data
- AI provided (Claude): src/analytics/ask_parser.py, src/analytics/ask_engine.py, src/dashboard/ask.py, tests/test_ask.py, the app.py page integration, the page count update in tests/test_daytime_page.py and this documentation.
- Design: the page is rule-based and calls no language model. Question text never becomes SQL.
- AI mistake: the first margin definition shown to users left out the 22% refund term that the calculation includes.
- Fix: the definition now states the term.
- My check: ran the fast suite (237 passed) and the slow suite (27 passed) locally.
- AI mistake: ranking questions worded as "loss" gave the reverse answer, for example naming Bengaluru as the highest loss per night order.
- Detected by: AI audit with extra ranking questions.
- Fix: loss wording now ranks by lowest margin, with a note on the page and 4 new tests.
- My check: ran the fast suite (241 passed) and checked the question in the browser.
- Live check: opened every page in an incognito window and checked the loss question on Ask the Data.

## 2026-12-27, final audit fixes
- AI mistake: one data quality impact count (legacy orders mis-flagged for night) depended on row order, giving 16,167 and 16,163 on different builds.
- Also found: the README rebuild steps left out the two economics commands.
- Detected by: AI audit rebuilding from the raw data.
- Fix: sort before removing repeated IDs (16,043) and add the missing commands.
