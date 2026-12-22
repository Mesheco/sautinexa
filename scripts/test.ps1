# Runs every automated check. Your own SautiNexa data is not touched.

. (Join-Path $PSScriptRoot "common.ps1")

$python = Get-ProjectPython

Push-Location $Backend
try {
    Invoke-Checked "Checking the backend code style" { & $python -m ruff check . }
    Invoke-Checked "Testing the backend" { & $python -m pytest }
}
finally { Pop-Location }

Push-Location $Frontend
try {
    Invoke-Checked "Testing the dashboard" { npm test }
    Invoke-Checked "Building the dashboard" { npm run build }
}
finally { Pop-Location }

Write-Host ""
Write-Host "All checks passed." -ForegroundColor Green
