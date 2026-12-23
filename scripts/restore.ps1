# Puts back a backup when SautiNexa does not start. Otherwise, use the Settings page.

. (Join-Path $PSScriptRoot "common.ps1")

$python = Get-ProjectPython
if (Test-PortInUse 8000) {
    throw "SautiNexa is running. Press Ctrl+C in its window first, or restore from its Settings page."
}

Push-Location $Backend
try { & $python -m app.backup restore }
finally { Pop-Location }
