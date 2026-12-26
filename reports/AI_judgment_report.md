# AI judgment report

## Where AI was used

An AI assistant (Claude) wrote most of the code: ingestion, cleaning SQL, economics, experiment statistics, dashboard pages and tests. It drafted the documents, this report and the CFO recommendation.

## What I did

- Ran each step on my own machine, ran the tests, and returned the output and screenshots.
- Set the working rules: continue the existing project, one step at a time, approval before changing existing files.
- Asked the organisers about sharing derived tables (see DATA_NOTICE.md).
- Committed and pushed the work, and deployed the dashboard.
- Accepted the AI-drafted CFO recommendation without changes.

## How the work was verified

- SQL results were recomputed in pandas, including the 12 answers and order economics.
- Row and GMV reconciliation tracks every row removed during cleaning.
- Automated tests, with output saved in docs/evidence.
- Dashboard figures were compared with the validated answers.

## An AI error in the dashboard

The chart of night orders per customer lost its '5 or more' bar (about 2,000 of 8,968 customers) because the text labels were treated as numbers. All tests passed. It was found when the AI reviewed my screenshot. The axis was set to categories and a test was added.

## AI errors recorded during the analysis

Copied from docs/ai_usage_log.md. 'My' in the log refers to the author.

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
