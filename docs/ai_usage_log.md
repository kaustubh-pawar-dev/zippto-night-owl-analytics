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
