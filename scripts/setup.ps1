# Installs what SautiNexa needs, inside this folder only. Safe to run again.

. (Join-Path $PSScriptRoot "common.ps1")

$python = Find-Python
if (-not $python -or -not (Test-NodeVersion (Get-ToolVersion "node" @("--version")))) {
    throw "Python or Node.js is missing or too old. Run .\scripts\check.ps1 to see what to install."
}

if (-not (Test-Path (Join-Path $Backend ".venv"))) {
    Invoke-Checked "Creating a private Python environment" {
        $arguments = $python.Arguments + @("-m", "venv", (Join-Path $Backend ".venv"))
        & $python.Program @arguments
    }
}

$projectPython = Get-ProjectPython
Invoke-Checked "Installing the backend libraries" {
    & $projectPython -m pip install --disable-pip-version-check -r (Join-Path $Backend "requirements-dev.txt")
}
Push-Location $Backend
try {
    Invoke-Checked "Backing up your data, if there is any" { & $projectPython -m app.backup auto }
}
finally { Pop-Location }
Invoke-Checked "Preparing the database" {
    & $projectPython -m alembic -c (Join-Path $Backend "alembic.ini") upgrade head
}

Push-Location $Frontend
try {
    Invoke-Checked "Installing the dashboard libraries" { npm ci }
    Invoke-Checked "Preparing the pages for phones" { npm run build }
}
finally { Pop-Location }

# About 775 MB the first time. If the internet drops, run setup again and it continues.
Push-Location $Backend
try {
    Invoke-Checked "Installing the speech models" { & $projectPython -m app.speech.models }
}
finally { Pop-Location }

Write-Host ""
Write-Host "Setup finished. Start SautiNexa with .\scripts\start.ps1" -ForegroundColor Green
