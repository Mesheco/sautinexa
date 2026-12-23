# Starts SautiNexa and opens it in your browser. Press Ctrl+C here to stop it.

param([switch]$NoBrowser)

. (Join-Path $PSScriptRoot "common.ps1")

$python = Get-ProjectPython
$vite = Join-Path $Frontend "node_modules/vite/bin/vite.js"
if (-not (Test-Path $vite)) { throw "The dashboard is not set up yet. Run .\scripts\setup.ps1 first." }

# An update can need new libraries. Say so here, instead of stopping with a Python error later.
& $python -c "import importlib.util as u, sys; sys.exit(not all(map(u.find_spec, ['docx', 'reportlab', 'pg8000', 'cryptography', 'segno'])))"
if ($LASTEXITCODE -ne 0) { throw "This version needs new parts. Run .\scripts\setup.ps1 first." }

foreach ($port in 8000, 5173) {
    if (Test-PortInUse $port) {
        throw "Port $port is already in use. SautiNexa may already be running in another window."
    }
}

# A copy from before anything changes, outside this folder. See app/backup.py.
Write-Host ""
Write-Host "== Backing up your data" -ForegroundColor Cyan
Push-Location $Backend
try { & $python -m app.backup auto }
finally { Pop-Location }
if ($LASTEXITCODE -eq 2) { throw "SautiNexa did not start, because its data file is damaged. See above." }
if ($LASTEXITCODE -ne 0) {
    Write-Host "SautiNexa starts without a new backup. Copy the message above when you ask for help." -ForegroundColor Yellow
}

Invoke-Checked "Updating the database" {
    & $python -m alembic -c (Join-Path $Backend "alembic.ini") upgrade head
}

Write-Host ""
Write-Host "== Starting the backend" -ForegroundColor Cyan
$server = Start-Process -FilePath $python -WorkingDirectory $Backend -NoNewWindow -PassThru `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--no-access-log"

try {
    $ready = $false
    for ($try = 0; $try -lt 240 -and -not $ready; $try++) {
        if ($server.HasExited) { throw "The backend stopped. The reason is in the messages above." }
        Start-Sleep -Milliseconds 500
        $ready = Test-PortInUse 8000
    }
    if (-not $ready) { throw "The backend did not start within 2 minutes." }

    Write-Host ""
    Write-Host "SautiNexa is running at http://127.0.0.1:5173 (press Ctrl+C to stop)" -ForegroundColor Green
    Push-Location $Frontend
    try {
        if ($NoBrowser) { node $vite } else { node $vite --open }
    }
    finally { Pop-Location }
}
finally {
    if (-not $server.HasExited) { Stop-Process -Id $server.Id -ErrorAction SilentlyContinue }
}
