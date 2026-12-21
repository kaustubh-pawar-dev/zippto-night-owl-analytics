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
