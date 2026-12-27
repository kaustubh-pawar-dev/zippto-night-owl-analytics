# Zippto Night Owl: Requirements Traceability Matrix

Version 1, 21 December 2026. Deadline: 27 December 2026, 11:59 PM IST.
Source: the master prompt. The official portal brief has not been checked yet.

Status values: NS = not started, IP = in progress, V = verified (needs evidence that you ran), BL = blocked.
"Ev" = evidence file or link that must exist before a row can be V.

## Status on 27 December 2026

| Area | Evidence | Status |
|---|---|---|
| M1 data quality | outputs/data_quality, Data Quality page | Verified |
| M2 unit economics | outputs/economics, financial_check.csv, Unit Economics page | Verified |
| M3 twelve questions | docs/business_answers.md, answer_check.csv, Business Questions page | Verified |
| M4 experiment | outputs/experiments, Experiment Intelligence page | Verified |
| M5 dashboard | Live URL, docs/evidence | Original 8 pages: verified locally and in live incognito. Ninth page (Daytime Habit Analysis): checked locally and in live incognito. Open: live CSV download on the original 8 pages, phone layout. Not built: date, store, night/day and status filters; order-level drill-down |
| M6 CFO memo | reports/CFO_memo.pdf (one page) | Verified |
| M7 AI judgment | reports/AI_judgment_report.pdf | Verified; personal-contribution statements confirmed by the author |
| Full report | reports/Zippto_report.md | Verified public access; shorter than the 23-section plan in row D1 |
| Bonus B1 daytime habit | outputs/daytime_habit/summary.csv, test_daytime_habit.py, test_daytime_page.py | Verified locally and on the live dashboard |
| Bonus B2 four-week forecast | outputs/forecast, test_forecast.py, test_forecast_leakage.py, test_forecast_outlook.py, test_forecast_page.py | Verified locally (fast suite: 178 passed, 27 slow tests deselected). Committed (8d5d304), pushed and live, as confirmed by the author |
| Bonus B3 Ask the Data | src/analytics/ask_engine.py, ask_parser.py, src/dashboard/ask.py, test_ask.py | Verified locally (fast suite: 241 passed; slow suite: 27 passed, run before the loss-wording fix). Pushed and verified on the live dashboard |
| CI workflow (T2) | none | Not started |
| Submission description and final audit | Final audit checks | In progress: description drafted; audit checks D1-D8 done; portal brief not checked |

The detailed rows below are the original plan. Where the two differ, this table is current.
O1 is resolved (the official questions were received). O2 is still open.

## Open items

| ID | Missing or to confirm | Blocks |
|---|---|---|
| O1 | Exact text of the 12 business questions | M3, dashboard page 7, report section 10 |
| O2 | Official portal brief (weights, bonus split, submission form) | Final audit |
| O3 | Permission to redistribute the dataset | Committing data; until confirmed, no raw or row-level data in Git |
| O4 | Cost key is `packaging_cost_per_order` in the file, `packaging_cost_per_order_inr` in the prompt | Use the file |
| O5 | No items table in the ZIP | Item-level analysis is out of scope |

## M1 Data quality (12 points)

| ID | Requirement | Step | Implementation | Test | Ev |
|---|---|---|---|---|---|
| M1.1 | Profile all 7 files: sizes, rows, columns, types, nulls, uniques, duplicates, ranges, distributions, invalid and negative values, categories | 5-6 | src/ingestion | tests/test_ingestion.py | outputs/data_quality/profile.json |
| M1.2 | Referential integrity, assignment consistency, cost config validity | 6-7 | src/cleaning | test_integrity.py | issue_register.csv |
| M1.3 | Exact, ID-level and conflicting duplicates; customer and assignment duplicates; audit of removed rows | 9 | sql/cleaning | test_duplicates.py | dedup_audit.csv |
| M1.4 | City variants mapped explicitly; unknowns flagged | 8 | config + sql/cleaning | test_city.py | city_mapping.csv |
| M1.5 | UTC/IST normalisation with documented evidence; UTC, IST, date, hour, weekday, week, band, night flag, store-night ID | 8 | sql/staging | test_time.py (23:59, 00:00, 03:59, 04:00) | timezone_evidence.csv |
| M1.6 | Refunds: full, partial, unmatched, negative values, fee reversal; no order-count inflation or double count | 9 | sql/cleaning | test_refunds.py | refund_reconciliation.csv |
| M1.7 | Test orders excluded and counted | 9 | sql/cleaning | test_test_orders.py | test_order_audit.csv |
| M1.8 | Other checks: missing IDs, statuses, delivery times, assignment and launch timing, observation period, city mismatch, money and cost values, joins | 7 | src/cleaning | test_quality.py | issue_register.csv |
| M1.9 | Issue register (issue, rule, rows affected, fix, before, after, impact) and decision log | 11 | docs | test_reconciliation.py | data_quality_report.md |
| M1.10 | Clean tables, data dictionary, automated checks, row and money reconciliation | 10-11 | sql/marts, scripts | full pipeline run | reconciliation.json |

## M2 Unit economics (18 points)

| ID | Requirement | Step | Implementation | Test | Ev |
|---|---|---|---|---|---|
| M2.1 | Config-driven definitions; no hardcoded costs | 12 | config/settings.json, src/economics | test_config.py | methodology.md |
| M2.2 | Order level: GMV, discount, net merchandise value, goods margin, fee, net revenue, rider, packaging, night store, refund, CM, CM%, positive flag | 13 | sql/marts | test_economics.py (hand-checked rows) | outputs/economics |
| M2.3 | All 24 rider cost hours, IST join, no fan-out, missing handled | 12-13 | sql/marts | test_cost_join.py | join_check.csv |
| M2.4 | Night store cost per night-enabled store per night since launch, including zero-order nights; allocated and fully loaded; incremental view; reconciliation | 14 | sql/marts | test_allocation.py | store_night.parquet |
| M2.5 | Breakdowns: city, hour, band, week, group, store, store-night, night/day, before/after, free/control | 15 | src/analytics | test_breakdowns.py | profitability tables |
| M2.6 | Margin-positive, profitable and losing cities, best hours, weak stores, free-delivery effect, break-even volume and AOV, sensitivity | 15 | src/economics | test_breakeven.py | economics summary |
| M2.7 | Validation cases: positive, negative, refund, free, paid, night, day, zero-order night, allocation, lookup, reconciliation | 16 | tests | pytest | test log |

## M3 Business questions (20 points)

| ID | Requirement | Step | Implementation | Test | Ev |
|---|---|---|---|---|---|
| M3.01-M3.12 | One row each once received: exact text, objective, metric, tables, filters, SQL file q01-q12, result, interpretation, recommendation, limitations | 17-18 | sql/business_questions | test_questions.py | outputs/business_answers |
| M3.13 | Independent check of every result; final 12-answer table in report | 19 | docs | second-method comparison | answer_register.md |

## M4 Experiment (20 points)

| ID | Requirement | Step | Implementation | Test | Ev |
|---|---|---|---|---|---|
| M4.1 | Groups, unit, dates, population, window, exposure limits; intention to treat including zero-order customers | 20 | src/experimentation | test_population.py | methodology |
| M4.2 | Counts, ratio, SRM, duplicates, missing, contamination | 20 | same | test_assignment.py | srm.json |
| M4.3 | Pre-period balance: orders, GMV, AOV, margin, city, tenure; standardised differences | 21 | same | test_balance.py | balance.csv |
| M4.4 | Conversion (purchase, not session), frequency, repeat, night and day frequency | 22 | same | test_metrics.py | kpi.csv |
| M4.5 | AOV, margin per order and per assigned customer, GMV per customer, fee revenue | 23 | same | test_metrics.py | kpi.csv |
| M4.6 | n, estimates, absolute and relative lift, 95% CI, p, statistical and business significance; clustered methods; zero denominators; multiplicity; primary vs exploratory; fixed seed | 24 | same | test_statistics.py | intervals.csv |
| M4.7 | Weekly effects (conversion, frequency, AOV, margin, night share), treatment-by-week, novelty verdict | 25 | same | test_novelty.py | weekly.csv + figure |
| M4.8 | Sensitivity: refunds, outliers, windows, clustering, imbalance, missing data, contamination, timezone, cost allocation | 26 | same | test_sensitivity.py | sensitivity.csv |
| M4.9 | Limitations, how it could be wrong, business interpretation | 26 | docs | review | experiment_report.md |

## M5 Live dashboard (12 points)

| ID | Requirement | Step | Implementation | Test | Ev |
|---|---|---|---|---|---|
| M5.1 | Real precomputed data, caching, Parquet, free-tier limits, one shared KPI layer | 27-28 | src/analytics, app.py | test_kpis.py | marts |
| M5.2 | Design, INR and % formats, tooltips, definitions, loading, empty and error states | 28 | app | manual checklist | screenshots |
| M5.3 | KPIs: orders, GMV, AOV, net revenue, CM, CM/order, CM%, repeat, on-time, night share, active customers, refunds, free-delivery impact | 29 | src/analytics | test_kpis.py | reconciliation |
| M5.4 | Page 1 Executive: cards, order/GMV/CM trends, city, night vs day, insights | 29 | pages | smoke test | live URL |
| M5.5 | Page 2 Economics: waterfall, hourly, city, cost mix, store-night, break-even, distribution, heatmap | 30 | pages | smoke test | live URL |
| M5.6 | Page 3 Experiment: comparisons, intervals, weekly, novelty, balance, interpretation | 31 | pages | smoke test | live URL |
| M5.7 | Page 4 Customers: repeat, frequency, night and day behaviour, cohorts, value | 32 | pages | smoke test | live URL |
| M5.8 | Page 5 Operations: on-time by city and hour, stores, rider cost, night operations | 33 | pages | smoke test | live URL |
| M5.9 | Page 6 Quality: raw vs clean, issues, duplicates, refunds, tests, timestamps, audit | 34 | pages | smoke test | live URL |
| M5.10 | Page 7 Questions: all 12 with metrics, interpretation, SQL reference | 35 | pages | smoke test | live URL |
| M5.11 | Page 8 CFO: recommendation, 3 evidence points, risks, scenarios, assumptions | 36 | pages | smoke test | live URL |
| M5.12 | Filters city, hour band, week, group (plus date, store, night/day, status), combined | 37 | shared filter module | test_filters.py | checklist |
| M5.13 | Drill City > Store > Store-night > Order, paged tables, CSV export | 37 | pages | test_drilldown.py | checklist |
| M5.14 | Every page and filter, empty cases, mobile, incognito, refresh, restart | 38, 46 | tests | AppTest + manual | checklist |

## M6 CFO memo (10 points) and M7 AI judgment (8 points)

| ID | Requirement | Step | Test | Ev |
|---|---|---|---|---|
| M6.1 | Decision, 3 evidence points, financial impact, risks, actions, monitoring; numbers match outputs | 43 | number cross-check | memo |
| M6.2 | Exactly one page, standalone PDF and inside report | 43 | page count = 1 | reports/cfo_memo.pdf |
| M7.1 | Where AI helped, what it generated, checks, accepted, rejected, one real AI error with detection and fix, human judgment | 1 onward, 44 | log review | docs/ai_usage_log.md |
| M7.2 | How SQL, cleaning, formulas, statistics and dashboard were verified | 44 | evidence links | AI judgment report |

## Bonus (up to 30), after mandatory work

| ID | Requirement | Step | Test | Ev |
|---|---|---|---|---|
| B1 | Daytime habit: night vs non-night users, frequency, GMV, margin, repeat, pre/post, selection bias, no causal overclaim | 39 | test_habit.py | analysis |
| B2 | 4-week city forecast: seasonal naive, model, rolling-origin, MAE, RMSE, WAPE, intervals, assumptions, limits | 40 | test_forecast_leakage.py | backtest |
| B3 | Ask the data: local, deterministic, read-only, allow-list, shows SQL, definition, result, limits | 41 | test_ask.py | live URL |

## Testing, documentation, repository, deployment, submission

| ID | Requirement | Step | Validation / evidence |
|---|---|---|---|
| T1 | Unit, integration and reconciliation tests; coverage; run commands | every step, 48 | pytest and coverage logs |
| T2 | CI workflow | 45 | green run on GitHub |
| D1 | Report with all 23 sections in the prompt, charts from real results, public PDF | 42, 47 | incognito open |
| D2 | README: title, problem, summary, both links, architecture, data, stack, structure, install, pipeline, SQL, tests, dashboard, findings, limits, reproducibility, status | 45 | link check |
| D3 | Data dictionary, architecture, methodology, quality, experiment, deployment, reproduction, interview guide | 45, 50 | fresh-clone run |
| G1 | Public repo created after 21 Dec 00:00; real commits across the build; no date manipulation | 4 onward | git log |
| G2 | No venv, cache, secrets, temp files; dataset permission respected | 4, 49 | repo audit |
| P1 | Public dashboard without login; pinned dependencies; no local paths | early deploy, 46 | incognito test |
| Q1 | SQL or notebook in repo | 18 | repo |
| Q2 | Description of 600 characters or fewer: what, how, next | 52 | character count |
| Q3 | Final URLs (repo, dashboard, report) reviewed by you before locking | 51-52 | your sign-off |
| W1 | 20-minute walkthrough: you can explain every module and line | every step, 50 | mock interview |
| A1 | Independent row-by-row final audit; all defects fixed | 48-51 | audit record |

## Execution rules (apply to every step)

One step per reply, wait for NEXT, complete code, PowerShell, no placeholders or invented results, recheck this matrix and the brief before each phase, mark V only on your output.

## Suggested pacing

| Date | Steps |
|---|---|
| 21 Dec | 1-7 |
| 22 Dec | 8-16, first minimal deployment of real data |
| 23 Dec | 17-26 |
| 24 Dec | 27-38 |
| 25 Dec | 42-47 |
| 26 Dec | 48-51, then bonus 39-41 only if everything else is V |
| 27 Dec | Buffer and submission |

## Progress log

- 2026-12-21: Steps 1-3 verified (environment, dependencies, configuration, 7 tests passed). No M1-M7 requirement is verified yet.
- 2026-12-21: Steps 4-6 done (repository, source inventory, column profile). M1.1 has evidence in outputs/data_quality; all other M1-M7 items remain open.

- 2026-12-21: Steps 1-16 verified from GitHub (commit c00d141, 57 tests). Dataset v1.1 confirmed identical to v1. Official 12 questions received. Steps 17-18 add q01-q12 SQL, an independent pandas check and docs/business_answers.md (M3 pending final report table).

- 2026-12-22: Steps 17-24 verified from GitHub (commit ebcfba8, 85 tests). Step 25 finds the night-order uplift fades from +36.6% in week 1 to about 0% in week 8; the earlier 8-week average (+14.9%) must be reported with this caveat, including the Q12 caveat in docs/business_answers.md.
- 2026-12-27: Bonus B1 checked locally: 30 tests passed across four test files, page checked in browser, all-customers CSV download matched. Live deployment not verified.
- 2026-12-27: Bonus B1 pushed (b34798a) and checked in live incognito: page loads, both customer views match, CSV download matched.

- 2026-12-27: Bonus B2 checked locally: forecast page added as the tenth page, 19 page tests and 178 fast tests passed. Page checked in browser for all cities, Mumbai, and Mumbai with Gurugram, before a chart colour and table heading fix. Not yet committed or verified live.
- 2026-12-27: Bonus B2 committed (8d5d304), pushed and live, as confirmed by the author. This supersedes the B2 status in the entry above.
- 2026-12-27: Bonus B3 Ask the Data checked locally on Windows: 237 fast tests and 27 slow tests passed. Not yet committed or verified live.
- 2026-12-27: Bonus B3 audit found loss-wording rankings reversed; fixed, 241 fast tests passed, and the night-order loss question checked in the browser.
- 2026-12-27: Bonus B3 pushed and checked in live incognito: the author confirmed every page opens correctly, and the night-order loss question on Ask the Data names Hyderabad.
