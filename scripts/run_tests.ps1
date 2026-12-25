# Run the tests with live progress and, optionally, a saved evidence file.
#   .\scripts\run_tests.ps1 -Quick                          quick tests only
#   .\scripts\run_tests.ps1 -Evidence .\docs\evidence\x.txt full suite, saved
param([switch]$Quick, [string]$Evidence = "")

$root = (Get-Location).Path
$env:PYTHONUNBUFFERED = "1"   # show lines as they happen instead of in chunks
$arguments = @("-m", "pytest", "-v")
if ($Quick) { $arguments += @("-m", "not slow") }

# Lines are collected in memory and written once at the end, so the file
# is never locked or half-written while the tests run.
$lines = New-Object System.Collections.Generic.List[string]
& .\.venv\Scripts\python.exe @arguments 2>&1 | ForEach-Object {
    $line = "$_".Replace($root, "<project>")
    $line
    $lines.Add($line)
}
$code = $LASTEXITCODE
if ($Evidence) { Set-Content -Path $Evidence -Value $lines -Encoding utf8 }
exit $code
